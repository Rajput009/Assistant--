from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from backend.common.config import settings
from backend.common.middleware import AuditLogMiddleware
from backend.common.telemetry import instrument_fastapi
from typing import List, Dict, Any
import logging

# ========= APP SETUP =========
app = instrument_fastapi(
    FastAPI(title="MediCore Clinical Decision Support", version="0.1.0"),
    service_name="cds"
)
app.add_middleware(AuditLogMiddleware)

logger = logging.getLogger(__name__)

# ========= HEALTH =========
class Health(BaseModel):
    status: str
    service: str
    env: str

@app.get("/health", response_model=Health)
def health():
    return Health(status="ok", service="cds", env=settings.env)

# ========= CDS ARTIFACT CODE =========
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from backend.common.config import settings
from backend.common.middleware import AuditLogMiddleware
from backend.common.telemetry import instrument_fastapi
from typing import List, Dict, Any, Optional
import numpy as np
from datetime import datetime, timedelta
import json
import logging

app = instrument_fastapi(FastAPI(title="MediCore CDS", version="0.2.0"), service_name="cds")
app.add_middleware(AuditLogMiddleware)

logger = logging.getLogger(__name__)

class Health(BaseModel):
    status: str
    service: str
    env: str

@app.get("/health", response_model=Health)
def health():
    return Health(status="ok", service="cds", env=settings.env)

# ============= SEPSIS EARLY WARNING SYSTEM =============

class SepsisRiskRequest(BaseModel):
    patient_id: str
    heart_rate: float
    respiratory_rate: float
    temperature: float  # Celsius
    white_blood_count: float
    systolic_bp: float
    mental_status_score: int  # 0-15 (GCS)
    lactate: Optional[float] = None

class SepsisRiskResponse(BaseModel):
    patient_id: str
    risk_score: float
    risk_level: str
    recommendations: List[str]
    timestamp: datetime
    confidence: float

def calculate_sepsis_risk(data: SepsisRiskRequest) -> SepsisRiskResponse:
    """
    Simplified sepsis risk calculation based on qSOFA and SIRS criteria
    In production, this would use a validated ML model
    """
    risk_factors = 0
    recommendations = []
    
    # qSOFA criteria
    if data.systolic_bp < 100:
        risk_factors += 2
        recommendations.append("Monitor blood pressure closely - hypotension detected")
    
    if data.respiratory_rate >= 22:
        risk_factors += 1
        recommendations.append("Elevated respiratory rate - monitor for respiratory distress")
    
    if data.mental_status_score < 13:
        risk_factors += 1
        recommendations.append("Altered mental status - neurological assessment needed")
    
    # SIRS criteria
    if data.temperature < 36 or data.temperature > 38:
        risk_factors += 1
        recommendations.append("Temperature abnormal - consider infection workup")
    
    if data.heart_rate > 90:
        risk_factors += 1
        recommendations.append("Tachycardia present - monitor cardiovascular status")
    
    if data.white_blood_count > 12 or data.white_blood_count < 4:
        risk_factors += 1
        recommendations.append("Abnormal WBC count - infection suspected")
    
    if data.lactate and data.lactate > 2.0:
        risk_factors += 2
        recommendations.append("Elevated lactate - tissue hypoperfusion concern")
    
    # Calculate risk score (0-1)
    max_factors = 8
    risk_score = min(risk_factors / max_factors, 1.0)
    
    # Determine risk level
    if risk_score >= 0.7:
        risk_level = "HIGH"
        recommendations.append("IMMEDIATE: Consider sepsis protocol activation")
        recommendations.append("Obtain blood cultures and start empirical antibiotics")
    elif risk_score >= 0.4:
        risk_level = "MEDIUM"
        recommendations.append("Close monitoring required - reassess in 1-2 hours")
    else:
        risk_level = "LOW"
        recommendations.append("Continue routine monitoring")
    
    confidence = 0.85 if len(recommendations) > 2 else 0.65
    
    return SepsisRiskResponse(
        patient_id=data.patient_id,
        risk_score=risk_score,
        risk_level=risk_level,
        recommendations=recommendations,
        timestamp=datetime.now(),
        confidence=confidence
    )

@app.post("/sepsis-risk", response_model=SepsisRiskResponse)
def assess_sepsis_risk(request: SepsisRiskRequest):
    """Assess sepsis risk based on patient vitals and lab values"""
    try:
        result = calculate_sepsis_risk(request)
        logger.info(f"Sepsis risk assessment for patient {request.patient_id}: {result.risk_level}")
        return result
    except Exception as e:
        logger.error(f"Error in sepsis risk assessment: {str(e)}")
        raise HTTPException(status_code=500, detail="Risk assessment failed")

# ============= MEDICATION INTERACTION CHECKER =============

class MedicationInteractionRequest(BaseModel):
    patient_id: str
    medications: List[str]
    new_medication: str
    patient_age: int
    kidney_function: Optional[float] = None  # eGFR

class DrugInteraction(BaseModel):
    drug1: str
    drug2: str
    severity: str
    description: str
    recommendation: str

class MedicationInteractionResponse(BaseModel):
    patient_id: str
    interactions: List[DrugInteraction]
    dosage_adjustments: List[str]
    contraindications: List[str]
    monitoring_requirements: List[str]

# Simplified drug interaction database (in production, use comprehensive drug database)
DRUG_INTERACTIONS = {
    "warfarin": {
        "amiodarone": {"severity": "HIGH", "desc": "Increased bleeding risk", "rec": "Reduce warfarin dose by 25-50%"},
        "aspirin": {"severity": "MEDIUM", "desc": "Increased bleeding risk", "rec": "Monitor INR closely"},
    },
    "metformin": {
        "contrast": {"severity": "HIGH", "desc": "Lactic acidosis risk", "rec": "Hold metformin 48h after contrast"},
    },
    "digoxin": {
        "amiodarone": {"severity": "HIGH", "desc": "Increased digoxin levels", "rec": "Reduce digoxin dose by 50%"},
    }
}

@app.post("/medication-interactions", response_model=MedicationInteractionResponse)
def check_medication_interactions(request: MedicationInteractionRequest):
    """Check for drug interactions and provide dosing recommendations"""
    interactions = []
    adjustments = []
    contraindications = []
    monitoring = []
    
    # Check interactions with existing medications
    for existing_med in request.medications:
        existing_lower = existing_med.lower()
        new_lower = request.new_medication.lower()
        
        if existing_lower in DRUG_INTERACTIONS and new_lower in DRUG_INTERACTIONS[existing_lower]:
            interaction = DRUG_INTERACTIONS[existing_lower][new_lower]
            interactions.append(DrugInteraction(
                drug1=existing_med,
                drug2=request.new_medication,
                severity=interaction["severity"],
                description=interaction["desc"],
                recommendation=interaction["rec"]
            ))
    
    # Age-based considerations
    if request.patient_age > 65:
        adjustments.append("Consider reduced dosing for elderly patient")
        monitoring.append("Enhanced monitoring for age-related adverse effects")
    
    # Kidney function adjustments
    if request.kidney_function and request.kidney_function < 60:
        adjustments.append("Kidney function impaired - consider dose adjustment")
        monitoring.append("Monitor kidney function regularly")
    
    return MedicationInteractionResponse(
        patient_id=request.patient_id,
        interactions=interactions,
        dosage_adjustments=adjustments,
        contraindications=contraindications,
        monitoring_requirements=monitoring
    )

# ============= PREDICTIVE ANALYTICS =============

class PatientDeteriorationRequest(BaseModel):
    patient_id: str
    vital_signs: Dict[str, float]
    lab_values: Dict[str, float]
    medications: List[str]
    comorbidities: List[str]
    admission_diagnosis: str

class DeteriorationRiskResponse(BaseModel):
    patient_id: str
    risk_score: float
    risk_category: str
    time_to_event_hours: Optional[int]
    recommendations: List[str]
    early_warning_score: int

def calculate_early_warning_score(vitals: Dict[str, float]) -> int:
    """Calculate Modified Early Warning Score (MEWS)"""
    score = 0
    
    # Heart rate
    hr = vitals.get("heart_rate", 70)
    if hr < 40 or hr > 130: score += 3
    elif 40 <= hr < 50 or 110 < hr <= 130: score += 2
    elif 50 <= hr < 60 or 100 < hr <= 110: score += 1
    
    # Blood pressure (systolic)
    sbp = vitals.get("systolic_bp", 120)
    if sbp < 70 or sbp > 200: score += 3
    elif 70 <= sbp < 80 or 180 < sbp <= 200: score += 2
    elif 80 <= sbp < 100 or 160 < sbp <= 180: score += 1
    
    # Respiratory rate
    rr = vitals.get("respiratory_rate", 16)
    if rr < 9 or rr > 30: score += 3
    elif 9 <= rr < 12 or 25 < rr <= 30: score += 2
    elif 21 <= rr <= 25: score += 1
    
    # Temperature
    temp = vitals.get("temperature", 37.0)
    if temp < 35 or temp > 39: score += 2
    elif temp > 38.5: score += 1
    
    # Oxygen saturation
    spo2 = vitals.get("oxygen_saturation", 98)
    if spo2 < 85: score += 3
    elif 85 <= spo2 < 90: score += 2
    elif 90 <= spo2 < 95: score += 1
    
    return score

@app.post("/deterioration-risk", response_model=DeteriorationRiskResponse)
def assess_deterioration_risk(request: PatientDeteriorationRequest):
    """Predict patient deterioration risk"""
    
    mews_score = calculate_early_warning_score(request.vital_signs)
    
    # Risk modifiers based on comorbidities and medications
    risk_modifier = 0
    recommendations = []
    
    high_risk_conditions = ["sepsis", "heart failure", "copd", "diabetes"]
    for condition in request.comorbidities:
        if any(hr_condition in condition.lower() for hr_condition in high_risk_conditions):
            risk_modifier += 0.1
    
    # Base risk from MEWS
    base_risk = min(mews_score / 15.0, 1.0)
    final_risk = min(base_risk + risk_modifier, 1.0)
    
    # Risk categorization
    if final_risk >= 0.7 or mews_score >= 5:
        risk_category = "HIGH"
        time_to_event = 4
        recommendations.extend([
            "URGENT: Notify physician immediately",
            "Consider ICU consultation",
            "Increase monitoring frequency to q15 minutes",
            "Prepare for potential rapid response"
        ])
    elif final_risk >= 0.4 or mews_score >= 3:
        risk_category = "MEDIUM"
        time_to_event = 12
        recommendations.extend([
            "Increase monitoring to q30 minutes",
            "Notify primary team",
            "Review medication orders"
        ])
    else:
        risk_category = "LOW"
        time_to_event = None
        recommendations.append("Continue routine monitoring")
    
    return DeteriorationRiskResponse(
        patient_id=request.patient_id,
        risk_score=final_risk,
        risk_category=risk_category,
        time_to_event_hours=time_to_event,
        recommendations=recommendations,
        early_warning_score=mews_score
    )

# ============= READMISSION RISK ASSESSMENT =============

class ReadmissionRiskRequest(BaseModel):
    patient_id: str
    age: int
    length_of_stay: int
    discharge_diagnosis: str
    comorbidities: List[str]
    previous_admissions_30d: int
    social_factors: Dict[str, bool]  # e.g., {"lives_alone": True, "transportation": False}
    medication_adherence_score: Optional[float] = None

class ReadmissionRiskResponse(BaseModel):
    patient_id: str
    risk_score: float
    risk_level: str
    recommendations: List[str]
    discharge_planning_notes: List[str]

@app.post("/readmission-risk", response_model=ReadmissionRiskResponse)
def assess_readmission_risk(request: ReadmissionRiskRequest):
    """Assess 30-day readmission risk"""
    
    risk_score = 0.0
    recommendations = []
    discharge_notes = []
    
    # Age factor
    if request.age > 75:
        risk_score += 0.15
        discharge_notes.append("Elderly patient - enhanced discharge planning needed")
    elif request.age > 65:
        risk_score += 0.08
    
    # Length of stay
    if request.length_of_stay > 7:
        risk_score += 0.1
        recommendations.append("Extended LOS - ensure comprehensive discharge planning")
    
    # Previous admissions
    risk_score += request.previous_admissions_30d * 0.2
    if request.previous_admissions_30d > 0:
        recommendations.append("Recent admissions - identify and address underlying causes")
    
    # High-risk diagnoses
    high_risk_diagnoses = ["heart failure", "copd", "pneumonia", "sepsis", "diabetes"]
    diagnosis_lower = request.discharge_diagnosis.lower()
    if any(dx in diagnosis_lower for dx in high_risk_diagnoses):
        risk_score += 0.2
        recommendations.append("High-risk diagnosis - disease-specific discharge protocols")
    
    # Social factors
    if request.social_factors.get("lives_alone", False):
        risk_score += 0.1
        discharge_notes.append("Patient lives alone - arrange home health services")
    
    if not request.social_factors.get("transportation", True):
        risk_score += 0.05
        discharge_notes.append("Transportation issues - arrange follow-up appointments carefully")
    
    # Medication adherence
    if request.medication_adherence_score and request.medication_adherence_score < 0.8:
        risk_score += 0.15
        recommendations.append("Poor medication adherence - pharmacy consultation needed")
    
    risk_score = min(risk_score, 1.0)
    
    # Risk level determination
    if risk_score >= 0.6:
        risk_level = "HIGH"
        recommendations.extend([
            "High readmission risk - coordinate with case management",
            "Schedule follow-up within 7 days",
            "Consider transitional care program enrollment"
        ])
    elif risk_score >= 0.3:
        risk_level = "MEDIUM"
        recommendations.extend([
            "Standard discharge planning with close follow-up",
            "Ensure medication reconciliation completed"
        ])
    else:
        risk_level = "LOW"
        recommendations.append("Standard discharge procedures")
    
    return ReadmissionRiskResponse(
        patient_id=request.patient_id,
        risk_score=risk_score,
        risk_level=risk_level,
        recommendations=recommendations,
        discharge_planning_notes=discharge_notes
    )

# ============= CLINICAL PATHWAY RECOMMENDATIONS =============

class ClinicalPathwayRequest(BaseModel):
    patient_id: str
    diagnosis: str
    patient_age: int
    comorbidities: List[str]
    current_medications: List[str]
    allergies: List[str]

class PathwayStep(BaseModel):
    step: int
    description: str
    timeline: str
    responsible_role: str
    required: bool

class ClinicalPathwayResponse(BaseModel):
    patient_id: str
    diagnosis: str
    pathway_name: str
    steps: List[PathwayStep]
    monitoring_requirements: List[str]
    discharge_criteria: List[str]

# Simplified clinical pathways
CLINICAL_PATHWAYS = {
    "pneumonia": {
        "name": "Community-Acquired Pneumonia Pathway",
        "steps": [
            {"step": 1, "desc": "Obtain chest X-ray and blood cultures", "timeline": "Within 4 hours", "role": "Nurse", "required": True},
            {"step": 2, "desc": "Administer first dose of antibiotics", "timeline": "Within 6 hours", "role": "Nurse", "required": True},
            {"step": 3, "desc": "Assess severity using CURB-65 or PSI", "timeline": "Within 2 hours", "role": "Physician", "required": True},
            {"step": 4, "desc": "Daily assessment for clinical improvement", "timeline": "Daily", "role": "Physician", "required": True},
        ],
        "monitoring": ["Temperature q4h", "Oxygen saturation", "Respiratory rate", "Mental status"],
        "discharge": ["Afebrile >24h", "Stable vital signs", "Tolerating oral medications", "Oxygen saturation >90% on room air"]
    },
    "heart failure": {
        "name": "Acute Heart Failure Pathway", 
        "steps": [
            {"step": 1, "desc": "Obtain BNP or NT-proBNP", "timeline": "Within 2 hours", "role": "Nurse", "required": True},
            {"step": 2, "desc": "Echocardiogram if not done in past year", "timeline": "Within 24 hours", "role": "Technician", "required": True},
            {"step": 3, "desc": "Initiate or optimize ACE-I/ARB", "timeline": "Within 12 hours", "role": "Physician", "required": True},
            {"step": 4, "desc": "Daily weights and I/O monitoring", "timeline": "Daily", "role": "Nurse", "required": True},
        ],
        "monitoring": ["Daily weight", "I/O balance", "Creatinine", "Electrolytes"],
        "discharge": ["Euvolemic state", "Stable on oral medications", "Patient education completed", "Follow-up arranged within 7 days"]
    }
}

@app.post("/clinical-pathway", response_model=ClinicalPathwayResponse)
def get_clinical_pathway(request: ClinicalPathwayRequest):
    """Get evidence-based clinical pathway for diagnosis"""
    
    diagnosis_lower = request.diagnosis.lower()
    pathway_key = None
    
    for key in CLINICAL_PATHWAYS:
        if key in diagnosis_lower:
            pathway_key = key
            break
    
    if not pathway_key:
        # Default generic pathway
        return ClinicalPathwayResponse(
            patient_id=request.patient_id,
            diagnosis=request.diagnosis,
            pathway_name="Generic Care Pathway",
            steps=[
                PathwayStep(step=1, description="Complete clinical assessment", timeline="Within 2 hours", responsible_role="Physician", required=True),
                PathwayStep(step=2, description="Develop treatment plan", timeline="Within 4 hours", responsible_role="Physician", required=True),
                PathwayStep(step=3, description="Monitor response to treatment", timeline="Daily", responsible_role="Nurse", required=True),
            ],
            monitoring_requirements=["Vital signs q4h", "Clinical assessment daily"],
            discharge_criteria=["Clinically stable", "Treatment plan established"]
        )
    
    pathway = CLINICAL_PATHWAYS[pathway_key]
    
    steps = [
        PathwayStep(
            step=s["step"],
            description=s["desc"],
            timeline=s["timeline"],
            responsible_role=s["role"],
            required=s["required"]
        ) for s in pathway["steps"]
    ]
    
    return ClinicalPathwayResponse(
        patient_id=request.patient_id,
        diagnosis=request.diagnosis,
        pathway_name=pathway["name"],
        steps=steps,
        monitoring_requirements=pathway["monitoring"],
        discharge_criteria=pathway["discharge"]
    )

class PatientData(BaseModel):
    patient_id: str
    age: int
    weight: float
    conditions: List[str]
    medications: List[str]

class CDSRecommendation(BaseModel):
    patient_id: str
    alerts: List[str]
    recommendations: List[str]

@app.post("/cds/analyze", response_model=CDSRecommendation)
def analyze_patient(data: PatientData):
    try:
        alerts = []
        recs = []

        # Simple rules
        if data.age > 65 and "NSAID" in data.medications:
            alerts.append("Elderly patient on NSAIDs — check renal function")

        if "diabetes" in [c.lower() for c in data.conditions] and "steroids" in [m.lower() for m in data.medications]:
            alerts.append("Steroids in diabetic patient — monitor blood glucose")

        if data.weight > 120:
            recs.append("Consider weight-based dosing adjustments")

        return CDSRecommendation(
            patient_id=data.patient_id,
            alerts=alerts,
            recommendations=recs
        )
    except Exception as e:
        logger.error(f"CDS error: {str(e)}")
        raise HTTPException(status_code=500, detail="CDS failed")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8087)
