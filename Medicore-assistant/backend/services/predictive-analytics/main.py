from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from backend.common.config import settings
from backend.common.middleware import AuditLogMiddleware
from backend.common.telemetry import instrument_fastapi
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import numpy as np
import logging

# ========= APP SETUP =========
app = instrument_fastapi(
    FastAPI(title="MediCore Predictive Analytics", version="0.1.0"),
    service_name="predictive"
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
    return Health(status="ok", service="predictive", env=settings.env)

# ========= PREDICTIVE ARTIFACT CODE =========
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from backend.common.config import settings
from backend.common.middleware import AuditLogMiddleware
from backend.common.telemetry import instrument_fastapi
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import numpy as np
import json
import asyncio
import logging
from enum import Enum

app = instrument_fastapi(FastAPI(title="MediCore Predictive Analytics", version="0.1.0"), service_name="predictive-analytics")
app.add_middleware(AuditLogMiddleware)

logger = logging.getLogger(__name__)

class Health(BaseModel):
    status: str
    service: str
    env: str

@app.get("/health", response_model=Health)
def health():
    return Health(status="ok", service="predictive-analytics", env=settings.env)

# ============= PATIENT FLOW PREDICTION =============

class DepartmentType(str, Enum):
    EMERGENCY = "emergency"
    ICU = "icu"
    MEDICAL = "medical"
    SURGICAL = "surgical"
    MATERNITY = "maternity"

class PatientFlowPredictionRequest(BaseModel):
    department: DepartmentType
    forecast_hours: int = 24
    current_occupancy: int
    total_beds: int
    historical_data: Optional[Dict[str, Any]] = None

class BedDemandForecast(BaseModel):
    hour: int
    predicted_occupancy: int
    confidence_interval: Dict[str, int]  # {"lower": 45, "upper": 55}
    peak_probability: float

class PatientFlowPredictionResponse(BaseModel):
    department: DepartmentType
    forecast_period: str
    current_occupancy: int
    forecasts: List[BedDemandForecast]
    recommendations: List[str]
    overflow_risk: float
    discharge_opportunities: List[Dict[str, Any]]

def generate_bed_demand_forecast(
    department: DepartmentType, 
    current_occupancy: int, 
    total_beds: int, 
    hours: int
) -> List[BedDemandForecast]:
    """
    Generate bed demand forecast using simplified time series modeling
    In production, this would use sophisticated ML models trained on historical data
    """
    forecasts = []
    
    # Department-specific patterns
    patterns = {
        DepartmentType.EMERGENCY: {"base_trend": 0.05, "volatility": 0.15, "peak_hours": [14, 20]},
        DepartmentType.ICU: {"base_trend": 0.01, "volatility": 0.08, "peak_hours": [10, 16]},
        DepartmentType.MEDICAL: {"base_trend": -0.02, "volatility": 0.12, "peak_hours": [11, 17]},
        DepartmentType.SURGICAL: {"base_trend": -0.03, "volatility": 0.10, "peak_hours": [8, 13]},
        DepartmentType.MATERNITY: {"base_trend": 0.0, "volatility": 0.20, "peak_hours": [2, 18]}
    }
    
    pattern = patterns.get(department, patterns[DepartmentType.MEDICAL])
    current_hour = datetime.now().hour
    
    for h in range(hours):
        hour = (current_hour + h) % 24
        
        # Base trend
        trend = pattern["base_trend"] * h
        
        # Cyclical patterns (higher demand during peak hours)
        cyclical = 0
        for peak_hour in pattern["peak_hours"]:
            cyclical += 0.1 * np.exp(-((hour - peak_hour) ** 2) / 8)
        
        # Random variation
        random_factor = np.random.normal(0, pattern["volatility"])
        
        # Calculate predicted occupancy
        change_factor = trend + cyclical + random_factor
        predicted = max(0, min(total_beds, int(current_occupancy * (1 + change_factor))))
        
        # Confidence intervals
        volatility = pattern["volatility"]
        lower_bound = max(0, predicted - int(predicted * volatility * 1.96))
        upper_bound = min(total_beds, predicted + int(predicted * volatility * 1.96))
        
        # Peak probability (likelihood this will be a high-demand hour)
        peak_prob = min(0.95, max(0.05, (predicted / total_beds) + cyclical))
        
        forecasts.append(BedDemandForecast(
            hour=h,
            predicted_occupancy=predicted,
            confidence_interval={"lower": lower_bound, "upper": upper_bound},
            peak_probability=peak_prob
        ))
    
    return forecasts

@app.post("/patient-flow/forecast", response_model=PatientFlowPredictionResponse)
def predict_patient_flow(request: PatientFlowPredictionRequest):
    """Predict patient flow and bed demand for specified time period"""
    try:
        forecasts = generate_bed_demand_forecast(
            request.department,
            request.current_occupancy,
            request.total_beds,
            request.forecast_hours
        )
        
        # Calculate overflow risk
        peak_demand = max(f.predicted_occupancy for f in forecasts)
        overflow_risk = max(0.0, (peak_demand - request.total_beds * 0.85) / (request.total_beds * 0.15))
        
        # Generate recommendations
        recommendations = []
        if overflow_risk > 0.7:
            recommendations.extend([
                "HIGH OVERFLOW RISK: Implement surge protocols",
                "Consider transferring stable patients to other units",
                "Alert bed management team for early discharge planning"
            ])
        elif overflow_risk > 0.4:
            recommendations.extend([
                "MODERATE OVERFLOW RISK: Monitor closely",
                "Prepare discharge plans for borderline cases",
                "Consider delaying elective procedures"
            ])
        else:
            recommendations.append("Normal capacity expected")
        
        # Identify discharge opportunities
        discharge_opportunities = []
        if request.current_occupancy > request.total_beds * 0.8:
            discharge_opportunities = [
                {"patient_category": "Stable medical patients", "estimated_count": 3, "priority": "High"},
                {"patient_category": "Post-surgical day 2+", "estimated_count": 2, "priority": "Medium"},
                {"patient_category": "Observation status >24h", "estimated_count": 4, "priority": "Medium"}
            ]
        
        return PatientFlowPredictionResponse(
            department=request.department,
            forecast_period=f"{request.forecast_hours} hours",
            current_occupancy=request.current_occupancy,
            forecasts=forecasts,
            recommendations=recommendations,
            overflow_risk=overflow_risk,
            discharge_opportunities=discharge_opportunities
        )
        
    except Exception as e:
        logger.error(f"Error in patient flow prediction: {str(e)}")
        raise HTTPException(status_code=500, detail="Prediction failed")

# ============= RESOURCE DEMAND FORECASTING =============

class ResourceType(str, Enum):
    NURSING_STAFF = "nursing_staff"
    PHYSICIANS = "physicians"
    MEDICAL_EQUIPMENT = "medical_equipment"
    MEDICATIONS = "medications"
    BLOOD_PRODUCTS = "blood_products"

class ResourceDemandRequest(BaseModel):
    resource_type: ResourceType
    department: Optional[DepartmentType] = None
    forecast_days: int = 7
    current_inventory: Optional[int] = None
    usage_pattern: Optional[Dict[str, float]] = None

class ResourceForecast(BaseModel):
    day: int
    date: str
    predicted_demand: float
    confidence_level: float
    stockout_risk: float
    recommended_action: str

class ResourceDemandResponse(BaseModel):
    resource_type: ResourceType
    forecast_period: str
    forecasts: List[ResourceForecast]
    total_demand: float
    peak_demand_day: int
    recommendations: List[str]
    cost_impact: Optional[Dict[str, float]] = None

@app.post("/resource-demand/forecast", response_model=ResourceDemandResponse)
def predict_resource_demand(request: ResourceDemandRequest):
    """Predict resource demand and inventory needs"""
    try:
        forecasts = []
        base_date = datetime.now()
        
        # Resource-specific parameters
        resource_params = {
            ResourceType.NURSING_STAFF: {"base_demand": 1.2, "variability": 0.15, "seasonal": True},
            ResourceType.PHYSICIANS: {"base_demand": 0.8, "variability": 0.10, "seasonal": False},
            ResourceType.MEDICAL_EQUIPMENT: {"base_demand": 15.0, "variability": 0.20, "seasonal": True},
            ResourceType.MEDICATIONS: {"base_demand": 450.0, "variability": 0.25, "seasonal": True},
            ResourceType.BLOOD_PRODUCTS: {"base_demand": 8.5, "variability": 0.30, "seasonal": False}
        }
        
        params = resource_params.get(request.resource_type, resource_params[ResourceType.MEDICATIONS])
        total_demand = 0
        peak_day = 0
        max_demand = 0
        
        for day in range(request.forecast_days):
            forecast_date = base_date + timedelta(days=day)
            
            # Base demand with trend
            base_demand = params["base_demand"]
            
            # Day of week effects (higher demand on weekdays for most resources)
            day_of_week = forecast_date.weekday()
            if day_of_week < 5:  # Monday-Friday
                day_effect = 1.1
            else:  # Weekend
                day_effect = 0.8
            
            # Seasonal patterns
            seasonal_effect = 1.0
            if params["seasonal"]:
                # Simple seasonal pattern (higher in winter months)
                month = forecast_date.month
                if month in [12, 1, 2]:
                    seasonal_effect = 1.15
                elif month in [6, 7, 8]:
                    seasonal_effect = 0.95
            
            # Random variation
            random_factor = np.random.normal(1.0, params["variability"])
            
            # Calculate predicted demand
            predicted = base_demand * day_effect * seasonal_effect * random_factor
            total_demand += predicted
            
            if predicted > max_demand:
                max_demand = predicted
                peak_day = day
            
            # Confidence level (higher for shorter forecasts)
            confidence = max(0.6, 0.95 - (day * 0.05))
            
            # Stockout risk calculation
            if request.current_inventory:
                usage_rate = predicted
                days_of_supply = request.current_inventory / usage_rate
                stockout_risk = max(0.0, 1.0 - (days_of_supply / 3.0))
            else:
                stockout_risk = 0.1
            
            # Recommended action
            if stockout_risk > 0.7:
                action = "URGENT: Order immediately"
            elif stockout_risk > 0.4:
                action = "Order within 24 hours"
            elif stockout_risk > 0.2:
                action = "Monitor closely"
            else:
                action = "Normal operations"
            
            forecasts.append(ResourceForecast(
                day=day,
                date=forecast_date.strftime("%Y-%m-%d"),
                predicted_demand=round(predicted, 2),
                confidence_level=round(confidence, 3),
                stockout_risk=round(stockout_risk, 3),
                recommended_action=action
            ))
        
        # Generate recommendations
        recommendations = []
        avg_daily_demand = total_demand / request.forecast_days
        
        if request.current_inventory:
            days_supply = request.current_inventory / avg_daily_demand
            if days_supply < 2:
                recommendations.append("CRITICAL: Inventory critically low - emergency procurement needed")
            elif days_supply < 5:
                recommendations.append("LOW: Inventory below safety stock - expedite orders")
            elif days_supply > 30:
                recommendations.append("HIGH: Excess inventory - consider reducing orders")
        
        recommendations.extend([
            f"Peak demand expected on day {peak_day} ({(base_date + timedelta(days=peak_day)).strftime('%Y-%m-%d')})",
            f"Average daily demand: {avg_daily_demand:.1f} units",
            "Consider demand smoothing strategies during peak periods"
        ])
        
        # Cost impact estimation
        cost_impact = {
            "predicted_cost": total_demand * 50.0,  # Simplified cost calculation
            "savings_opportunity": total_demand * 5.0,
            "stockout_cost_risk": sum(f.stockout_risk for f in forecasts) * 200.0
        }
        
        return ResourceDemandResponse(
            resource_type=request.resource_type,
            forecast_period=f"{request.forecast_days} days",
            forecasts=forecasts,
            total_demand=round(total_demand, 2),
            peak_demand_day=peak_day,
            recommendations=recommendations,
            cost_impact=cost_impact
        )
        
    except Exception as e:
        logger.error(f"Error in resource demand prediction: {str(e)}")
        raise HTTPException(status_code=500, detail="Resource prediction failed")

# ============= INFECTION OUTBREAK DETECTION =============

class InfectionData(BaseModel):
    infection_type: str
    cases_today: int
    cases_7_days: List[int]  # Daily cases for past 7 days
    department: str
    patient_demographics: Dict[str, int]  # e.g., {"age_0_18": 2, "age_19_65": 5, "age_65+": 3}

class OutbreakAlert(BaseModel):
    alert_level: str  # "LOW", "MEDIUM", "HIGH", "CRITICAL"
    probability: float
    expected_cases_next_7_days: int
    recommendations: List[str]
    isolation_requirements: Dict[str, str]

class InfectionOutbreakRequest(BaseModel):
    facility_id: str
    infections: List[InfectionData]
    baseline_rates: Optional[Dict[str, float]] = None

class InfectionOutbreakResponse(BaseModel):
    facility_id: str
    assessment_timestamp: datetime
    overall_risk_level: str
    alerts: Dict[str, OutbreakAlert]
    immediate_actions: List[str]
    monitoring_plan: Dict[str, str]

def calculate_outbreak_probability(infection_data: InfectionData, baseline_rate: float = 0.02) -> OutbreakAlert:
    """Calculate outbreak probability using epidemiological models"""
    
    # Calculate 7-day moving average
    recent_cases = sum(infection_data.cases_7_days)
    avg_daily_cases = recent_cases / 7
    
    # Calculate reproduction number (simplified)
    if len(infection_data.cases_7_days) >= 2:
        recent_trend = sum(infection_data.cases_7_days[-3:]) / sum(infection_data.cases_7_days[-6:-3]) if sum(infection_data.cases_7_days[-6:-3]) > 0 else 1.0
    else:
        recent_trend = 1.0
    
    # Outbreak probability based on case doubling and trend
    if recent_trend > 1.5 and avg_daily_cases > baseline_rate * 100:
        probability = min(0.95, 0.6 + (recent_trend - 1.0) * 0.3)
        alert_level = "CRITICAL"
    elif recent_trend > 1.2 and avg_daily_cases > baseline_rate * 50:
        probability = min(0.8, 0.4 + (recent_trend - 1.0) * 0.2)
        alert_level = "HIGH"
    elif recent_trend > 1.1 or avg_daily_cases > baseline_rate * 20:
        probability = min(0.6, 0.2 + (recent_trend - 1.0) * 0.1)
        alert_level = "MEDIUM"
    else:
        probability = max(0.05, baseline_rate * 10)
        alert_level = "LOW"
    
    # Predict next 7 days cases
    expected_cases = int(avg_daily_cases * recent_trend * 7)
    
    # Generate recommendations based on alert level
    recommendations = []
    isolation_requirements = {}
    
    if alert_level == "CRITICAL":
        recommendations.extend([
            "IMMEDIATE: Implement outbreak protocols",
            "Contact infection control team",
            "Consider facility-wide screening",
            "Restrict visitor access",
            "Enhanced PPE protocols for all staff"
        ])
        isolation_requirements = {
            "type": "Contact and Droplet Precautions",
            "duration": "Until 2 negative tests 24h apart",
            "room": "Private room with negative pressure if available"
        }
    elif alert_level == "HIGH":
        recommendations.extend([
            "Increase surveillance testing",
            "Review infection control practices",
            "Consider cohorting affected patients",
            "Daily infection control rounds"
        ])
        isolation_requirements = {
            "type": "Contact Precautions",
            "duration": "Until clinically resolved + 24h",
            "room": "Private room preferred"
        }
    elif alert_level == "MEDIUM":
        recommendations.extend([
            "Enhanced monitoring and testing",
            "Review hand hygiene compliance",
            "Educate staff on infection prevention"
        ])
        isolation_requirements = {
            "type": "Standard Precautions Plus",
            "duration": "Until clinically resolved",
            "room": "Standard isolation as appropriate"
        }
    else:
        recommendations.append("Continue routine surveillance")
        isolation_requirements = {
            "type": "Standard Precautions",
            "duration": "As clinically indicated",
            "room": "Standard room assignment"
        }
    
    return OutbreakAlert(
        alert_level=alert_level,
        probability=round(probability, 3),
        expected_cases_next_7_days=expected_cases,
        recommendations=recommendations,
        isolation_requirements=isolation_requirements
    )

@app.post("/infection-outbreak/assess", response_model=InfectionOutbreakResponse)
def assess_infection_outbreak(request: InfectionOutbreakRequest):
    """Assess infection outbreak risk and provide recommendations"""
    try:
        alerts = {}
        overall_risk_scores = []
        immediate_actions = []
        
        # Baseline infection rates (infections per 1000 patient-days)
        default_baselines = {
            "clostridium_difficile": 0.5,
            "mrsa": 0.8,
            "vre": 0.3,
            "respiratory_virus": 2.0,
            "covid19": 1.0,
            "influenza": 1.5
        }
        
        for infection in request.infections:
            baseline_rate = request.baseline_rates.get(infection.infection_type, 
                                                    default_baselines.get(infection.infection_type, 0.5))
            
            alert = calculate_outbreak_probability(infection, baseline_rate)
            alerts[f"{infection.infection_type}_{infection.department}"] = alert
            
            # Convert alert level to numeric score for overall assessment
            score_map = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
            overall_risk_scores.append(score_map[alert.alert_level])
            
            # Collect immediate actions for high-risk infections
            if alert.alert_level in ["HIGH", "CRITICAL"]:
                immediate_actions.extend(alert.recommendations[:2])  # Take first 2 recommendations
        
        # Determine overall facility risk
        if not overall_risk_scores:
            overall_risk = "LOW"
        else:
            avg_score = sum(overall_risk_scores) / len(overall_risk_scores)
            if avg_score >= 3.5:
                overall_risk = "CRITICAL"
            elif avg_score >= 2.5:
                overall_risk = "HIGH"
            elif avg_score >= 1.5:
                overall_risk = "MEDIUM"
            else:
                overall_risk = "LOW"
        
        # Remove duplicate immediate actions
        immediate_actions = list(set(immediate_actions))
        
        # Create monitoring plan
        monitoring_plan = {
            "surveillance_frequency": "Daily" if overall_risk in ["HIGH", "CRITICAL"] else "Weekly",
            "testing_strategy": "Targeted screening of high-risk patients",
            "reporting_schedule": "Immediate notification for new cases",
            "review_frequency": "Daily huddles during outbreaks"
        }
        
        return InfectionOutbreakResponse(
            facility_id=request.facility_id,
            assessment_timestamp=datetime.now(),
            overall_risk_level=overall_risk,
            alerts=alerts,
            immediate_actions=immediate_actions,
            monitoring_plan=monitoring_plan
        )
        
    except Exception as e:
        logger.error(f"Error in infection outbreak assessment: {str(e)}")
        raise HTTPException(status_code=500, detail="Outbreak assessment failed")

# ============= EQUIPMENT MAINTENANCE PREDICTION =============

class EquipmentData(BaseModel):
    equipment_id: str
    equipment_type: str
    model: str
    installation_date: str
    last_maintenance: str
    usage_hours: float
    error_codes: List[str]
    performance_metrics: Dict[str, float]

class MaintenancePrediction(BaseModel):
    equipment_id: str
    failure_probability: float
    recommended_maintenance_date: str
    urgency_level: str
    estimated_cost: float
    potential_downtime_hours: int
    recommendations: List[str]

class EquipmentMaintenanceRequest(BaseModel):
    equipment_list: List[EquipmentData]
    prediction_horizon_days: int = 30

class EquipmentMaintenanceResponse(BaseModel):
    total_equipment_assessed: int
    predictions: List[MaintenancePrediction]
    high_risk_equipment: List[str]
    maintenance_schedule: Dict[str, List[str]]  # Date -> [equipment_ids]
    cost_estimate: float

@app.post("/equipment/maintenance-prediction", response_model=EquipmentMaintenanceResponse)
def predict_equipment_maintenance(request: EquipmentMaintenanceRequest):
    """Predict equipment maintenance needs and failure probabilities"""
    try:
        predictions = []
        high_risk_equipment = []
        maintenance_schedule = {}
        total_cost = 0.0
        
        for equipment in request.equipment_list:
            # Calculate equipment age
            install_date = datetime.strptime(equipment.installation_date, "%Y-%m-%d")
            age_days = (datetime.now() - install_date).days
            
            # Calculate days since last maintenance
            last_maint_date = datetime.strptime(equipment.last_maintenance, "%Y-%m-%d")
            days_since_maintenance = (datetime.now() - last_maint_date).days
            
            # Risk factors
            age_risk = min(1.0, age_days / 3650)  # Risk increases over 10 years
            maintenance_risk = min(1.0, days_since_maintenance / 180)  # Risk increases after 6 months
            usage_risk = min(1.0, equipment.usage_hours / 8760)  # Risk based on annual usage
            error_risk = min(1.0, len(equipment.error_codes) * 0.2)
            
            # Performance degradation risk
            perf_risk = 0.0
            if equipment.performance_metrics:
                # Simplified performance assessment
                efficiency = equipment.performance_metrics.get("efficiency", 100)
                reliability = equipment.performance_metrics.get("reliability", 100)
                perf_risk = max(0.0, 1.0 - min(efficiency, reliability) / 100)
            
            # Combined failure probability
            base_failure_prob = 0.1
            failure_probability = min(0.95, base_failure_prob + 
                                    age_risk * 0.3 + 
                                    maintenance_risk * 0.4 + 
                                    usage_risk * 0.2 + 
                                    error_risk * 0.3 + 
                                    perf_risk * 0.2)
            
            # Determine urgency and maintenance date
            if failure_probability > 0.7:
                urgency = "CRITICAL"
                maint_days = 3
            elif failure_probability > 0.5:
                urgency = "HIGH"
                maint_days = 7
            elif failure_probability > 0.3:
                urgency = "MEDIUM"
                maint_days = 14
            else:
                urgency = "LOW"
                maint_days = 30
            
            recommended_date = datetime.now() + timedelta(days=maint_days)
            
            # Cost estimation (simplified)
            base_cost = 500
            if equipment.equipment_type == "MRI":
                base_cost = 5000
            elif equipment.equipment_type == "CT_Scanner":
                base_cost = 3000
            elif equipment.equipment_type == "Ventilator":
                base_cost = 1500
            elif equipment.equipment_type == "IV_Pump":
                base_cost = 200
            
            estimated_cost = base_cost * (1 + failure_probability)
            total_cost += estimated_cost
            
            # Potential downtime
            downtime_hours = int(12 * failure_probability * (2 if urgency == "CRITICAL" else 1))
            
            # Recommendations
            recommendations = []
            if urgency == "CRITICAL":
                recommendations.extend([
                    "IMMEDIATE maintenance required",
                    "Consider backup equipment readiness",
                    "Notify clinical teams of potential downtime"
                ])
                high_risk_equipment.append(equipment.equipment_id)
            elif urgency == "HIGH":
                recommendations.extend([
                    "Schedule maintenance within 1 week",
                    "Order replacement parts if needed",
                    "Monitor closely for deterioration"
                ])
            else:
                recommendations.append("Include in routine maintenance schedule")
            
            predictions.append(MaintenancePrediction(
                equipment_id=equipment.equipment_id,
                failure_probability=round(failure_probability, 3),
                recommended_maintenance_date=recommended_date.strftime("%Y-%m-%d"),
                urgency_level=urgency,
                estimated_cost=round(estimated_cost, 2),
                potential_downtime_hours=downtime_hours,
                recommendations=recommendations
            ))
            
            # Add to maintenance schedule
            date_key = recommended_date.strftime("%Y-%m-%d")
            if date_key not in maintenance_schedule:
                maintenance_schedule[date_key] = []
            maintenance_schedule[date_key].append(equipment.equipment_id)
        
        return EquipmentMaintenanceResponse(
            total_equipment_assessed=len(request.equipment_list),
            predictions=predictions,
            high_risk_equipment=high_risk_equipment,
            maintenance_schedule=maintenance_schedule,
            cost_estimate=round(total_cost, 2)
        )
        
    except Exception as e:
        logger.error(f"Error in equipment maintenance prediction: {str(e)}")
        raise HTTPException(status_code=500, detail="Maintenance prediction failed")

# ============= COMPREHENSIVE DASHBOARD ANALYTICS =============

@app.get("/analytics/dashboard-summary")
async def get_dashboard_summary():
    """Get comprehensive analytics summary for dashboard"""
    try:
        # This would typically aggregate data from various sources
        summary = {
            "timestamp": datetime.now().isoformat(),
            "patient_flow": {
                "current_occupancy": 82.3,
                "predicted_peak_today": 89.1,
                "overflow_risk": 0.23,
                "discharge_candidates": 12
            },
            "clinical_alerts": {
                "active_sepsis_alerts": 3,
                "deterioration_warnings": 8,
                "medication_interactions": 2,
                "pathway_deviations": 5
            },
            "operational_metrics": {
                "staff_utilization": 94.2,
                "equipment_availability": 97.8,
                "resource_shortages": 1,
                "maintenance_due": 4
            },
            "financial_impact": {
                "daily_cost_savings": 6300.0,
                "revenue_opportunities": 4200.0,
                "efficiency_score": 92.5,
                "roi_projection": 8.4
            },
            "quality_indicators": {
                "patient_safety_score": 96.2,
                "infection_control_compliance": 98.7,
                "medication_error_rate": 0.08,
                "readmission_risk_score": 12.3
            }
        }
        
        return summary
        
    except Exception as e:
        logger.error(f"Error generating dashboard summary: {str(e)}")
        raise HTTPException(status_code=500, detail="Dashboard summary generation failed")


class AdmissionTrendRequest(BaseModel):
    past_admissions: List[int]  # daily counts
    horizon_days: int = 30

class AdmissionTrendResponse(BaseModel):
    forecast: List[int]
    avg_daily: float
    trend: str

@app.post("/predict/admissions", response_model=AdmissionTrendResponse)
def predict_admissions(request: AdmissionTrendRequest):
    try:
        if not request.past_admissions:
            return AdmissionTrendResponse(forecast=[0]*request.horizon_days, avg_daily=0, trend="stable")

        avg_daily = np.mean(request.past_admissions)
        trend = "stable"
        if len(request.past_admissions) > 6:
            if np.mean(request.past_admissions[-3:]) > np.mean(request.past_admissions[:3]) * 1.2:
                trend = "increasing"
            elif np.mean(request.past_admissions[-3:]) < np.mean(request.past_admissions[:3]) * 0.8:
                trend = "decreasing"

        forecast = [int(avg_daily)] * request.horizon_days
        return AdmissionTrendResponse(forecast=forecast, avg_daily=avg_daily, trend=trend)
    except Exception as e:
        logger.error(f"Predictive error: {str(e)}")
        raise HTTPException(status_code=500, detail="Prediction failed")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8086)
