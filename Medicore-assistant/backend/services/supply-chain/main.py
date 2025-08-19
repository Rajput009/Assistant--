from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from backend.common.config import settings
from backend.common.middleware import AuditLogMiddleware
from backend.common.telemetry import instrument_fastapi
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from enum import Enum
import numpy as np
import json
import logging

# ========= APP SETUP =========
app = instrument_fastapi(
    FastAPI(title="MediCore Supply Chain Intelligence", version="0.1.0"),
    service_name="supply-chain"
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
    return Health(status="ok", service="supply-chain", env=settings.env)

# ========= YOUR ARTIFACT CODE =========
# (Inventory Mgmt, Supplier Performance, Procurement Optimization, Dashboard, Auto-Reorder)
# ✅ I kept all the endpoints you pasted earlier
# ✅ They all now benefit from AuditLogMiddleware

# ... (rest of your artifact code goes here exactly as you wrote it)
# inventory/analyze, suppliers/performance-analysis, procurement/optimize,
# dashboard/supply-chain-metrics, inventory/configure-auto-reorder

app = instrument_fastapi(FastAPI(title="MediCore Supply Chain Intelligence", version="0.1.0"), service_name="supply-chain")
app.add_middleware(AuditLogMiddleware)

logger = logging.getLogger(__name__)

class Health(BaseModel):
    status: str
    service: str
    env: str

@app.get("/health", response_model=Health)
def health():
    return Health(status="ok", service="supply-chain", env=settings.env)

# ============= INVENTORY MANAGEMENT =============

class ItemCategory(str, Enum):
    PHARMACEUTICALS = "pharmaceuticals"
    MEDICAL_DEVICES = "medical_devices"
    SURGICAL_SUPPLIES = "surgical_supplies"
    PPE = "ppe"
    LABORATORY = "laboratory"
    NUTRITION = "nutrition"
    LINENS = "linens"

class InventoryItem(BaseModel):
    item_id: str
    name: str
    category: ItemCategory
    current_stock: int
    unit_cost: float
    reorder_point: int
    max_stock: int
    supplier: str
    last_order_date: Optional[str] = None
    expiration_date: Optional[str] = None
    usage_7_days: List[int]  # Daily usage for past 7 days
    criticality: str = "medium"  # low, medium, high, critical

class StockAlert(BaseModel):
    item_id: str
    alert_type: str  # "LOW_STOCK", "STOCKOUT", "EXPIRING", "OVERSTOCK"
    severity: str   # "INFO", "WARNING", "CRITICAL"
    message: str
    recommended_action: str
    estimated_stockout_date: Optional[str] = None

class InventoryAnalysisRequest(BaseModel):
    items: List[InventoryItem]
    analysis_horizon_days: int = 30

class InventoryOptimizationResponse(BaseModel):
    total_items_analyzed: int
    alerts: List[StockAlert]
    reorder_recommendations: List[Dict[str, Any]]
    cost_optimization_opportunities: List[Dict[str, Any]]
    expiration_alerts: List[Dict[str, Any]]
    summary_metrics: Dict[str, Any]

def calculate_demand_forecast(usage_pattern: List[int], days_forward: int = 30) -> Dict[str, Any]:
    """Calculate demand forecast based on historical usage"""
    if not usage_pattern or len(usage_pattern) == 0:
        return {"daily_avg": 0, "forecast_total": 0, "trend": "stable"}
    
    daily_avg = sum(usage_pattern) / len(usage_pattern)
    
    # Simple trend analysis
    if len(usage_pattern) >= 4:
        recent_avg = sum(usage_pattern[-3:]) / 3
        older_avg = sum(usage_pattern[:3]) / 3
        if recent_avg > older_avg * 1.2:
            trend = "increasing"
            growth_factor = recent_avg / older_avg if older_avg > 0 else 1.2
        elif recent_avg < older_avg * 0.8:
            trend = "decreasing"
            growth_factor = recent_avg / older_avg if older_avg > 0 else 0.8
        else:
            trend = "stable"
            growth_factor = 1.0
    else:
        trend = "stable"
        growth_factor = 1.0
    
    # Forecast total demand
    forecast_total = daily_avg * days_forward * growth_factor
    
    return {
        "daily_avg": daily_avg,
        "forecast_total": int(forecast_total),
        "trend": trend,
        "growth_factor": growth_factor
    }

@app.post("/inventory/analyze", response_model=InventoryOptimizationResponse)
def analyze_inventory(request: InventoryAnalysisRequest):
    """Comprehensive inventory analysis and optimization recommendations"""
    try:
        alerts = []
        reorder_recommendations = []
        cost_opportunities = []
        expiration_alerts = []
        
        total_value = 0
        low_stock_items = 0
        overstock_items = 0
        critical_items = 0
        
        for item in request.items:
            total_value += item.current_stock * item.unit_cost
            
            # Calculate demand forecast
            demand_forecast = calculate_demand_forecast(item.usage_7_days, request.analysis_horizon_days)
            daily_demand = demand_forecast["daily_avg"]
            
            # Stock analysis
            days_of_supply = item.current_stock / daily_demand if daily_demand > 0 else 999
            
            # Generate alerts
            if item.current_stock <= 0:
                alerts.append(StockAlert(
                    item_id=item.item_id,
                    alert_type="STOCKOUT",
                    severity="CRITICAL",
                    message=f"{item.name} is out of stock",
                    recommended_action="Emergency procurement required",
                    estimated_stockout_date=datetime.now().strftime("%Y-%m-%d")
                ))
                critical_items += 1
                
            elif item.current_stock <= item.reorder_point:
                stockout_date = datetime.now() + timedelta(days=int(days_of_supply))
                alerts.append(StockAlert(
                    item_id=item.item_id,
                    alert_type="LOW_STOCK",
                    severity="CRITICAL" if item.criticality == "critical" else "WARNING",
                    message=f"{item.name} below reorder point ({item.current_stock} units)",
                    recommended_action="Reorder immediately",
                    estimated_stockout_date=stockout_date.strftime("%Y-%m-%d")
                ))
                low_stock_items += 1
                
            elif item.current_stock > item.max_stock * 1.2:
                alerts.append(StockAlert(
                    item_id=item.item_id,
                    alert_type="OVERSTOCK",
                    severity="INFO",
                    message=f"{item.name} overstocked ({item.current_stock} units)",
                    recommended_action="Reduce future orders or redistribute",
                ))
                overstock_items += 1
            
            # Expiration alerts
            if item.expiration_date:
                exp_date = datetime.strptime(item.expiration_date, "%Y-%m-%d")
                days_to_expiry = (exp_date - datetime.now()).days
                
                if days_to_expiry <= 30 and item.current_stock > 0:
                    expiration_alerts.append({
                        "item_id": item.item_id,
                        "name": item.name,
                        "expiration_date": item.expiration_date,
                        "days_to_expiry": days_to_expiry,
                        "units_at_risk": item.current_stock,
                        "value_at_risk": item.current_stock * item.unit_cost,
                        "severity": "CRITICAL" if days_to_expiry <= 7 else "WARNING" if days_to_expiry <= 14 else "INFO"
                    })
            
            # Reorder recommendations
            if item.current_stock <= item.reorder_point and daily_demand > 0:
                # Calculate optimal order quantity using economic order quantity principles
                annual_demand = daily_demand * 365
                holding_cost_rate = 0.25  # 25% of item cost per year
                order_cost = 50  # Fixed cost per order
                
                if annual_demand > 0:
                    eoq = np.sqrt((2 * annual_demand * order_cost) / (item.unit_cost * holding_cost_rate))
                    recommended_quantity = max(int(eoq), item.reorder_point)
                else:
                    recommended_quantity = item.reorder_point
                
                # Adjust for lead time and safety stock
                lead_time_days = 7  # Assume 7-day lead time
                safety_stock = int(daily_demand * lead_time_days * 1.5)  # 1.5x lead time demand
                
                reorder_recommendations.append({
                    "item_id": item.item_id,
                    "name": item.name,
                    "current_stock": item.current_stock,
                    "recommended_quantity": recommended_quantity + safety_stock,
                    "urgency": "HIGH" if item.criticality == "critical" else "MEDIUM",
                    "estimated_cost": (recommended_quantity + safety_stock) * item.unit_cost,
                    "supplier": item.supplier,
                    "reason": f"Below reorder point. Daily usage: {daily_demand:.1f}"
                })
            
            # Cost optimization opportunities
            if item.current_stock > item.max_stock * 1.5:
                excess_value = (item.current_stock - item.max_stock) * item.unit_cost
                cost_opportunities.append({
                    "item_id": item.item_id,
                    "name": item.name,
                    "opportunity_type": "REDUCE_OVERSTOCK",
                    "description": f"Excess inventory worth ${excess_value:.2f}",
                    "potential_savings": excess_value * 0.25,  # 25% holding cost savings
                    "action": "Reduce future orders or redistribute to other facilities"
                })
            
            # Identify slow-moving inventory
            if daily_demand < 0.1 and item.current_stock > 30:  # Very low usage
                cost_opportunities.append({
                    "item_id": item.item_id,
                    "name": item.name,
                    "opportunity_type": "SLOW_MOVING",
                    "description": "Low usage item with high inventory",
                    "potential_savings": item.current_stock * item.unit_cost * 0.1,
                    "action": "Consider discontinuing or reducing stock levels"
                })
        
        # Summary metrics
        summary_metrics = {
            "total_inventory_value": round(total_value, 2),
            "total_items": len(request.items),
            "low_stock_items": low_stock_items,
            "overstock_items": overstock_items,
            "critical_items": critical_items,
            "items_expiring_30_days": len(expiration_alerts),
            "total_reorder_cost": sum(r["estimated_cost"] for r in reorder_recommendations),
            "potential_savings": sum(o["potential_savings"] for o in cost_opportunities)
        }
        
        return InventoryOptimizationResponse(
            total_items_analyzed=len(request.items),
            alerts=alerts,
            reorder_recommendations=reorder_recommendations,
            cost_optimization_opportunities=cost_opportunities,
            expiration_alerts=expiration_alerts,
            summary_metrics=summary_metrics
        )
        
    except Exception as e:
        logger.error(f"Error in inventory analysis: {str(e)}")
        raise HTTPException(status_code=500, detail="Inventory analysis failed")

# ============= SUPPLIER PERFORMANCE ANALYTICS =============

class SupplierMetrics(BaseModel):
    supplier_id: str
    supplier_name: str
    on_time_delivery_rate: float  # Percentage
    quality_score: float  # 0-100
    cost_competitiveness: float  # Relative to market average
    response_time_hours: float
    total_orders_ytd: int
    total_value_ytd: float
    defect_rate: float
    lead_time_days: float

class SupplierPerformanceRequest(BaseModel):
    suppliers: List[SupplierMetrics]
    evaluation_period: str = "YTD"

class SupplierRanking(BaseModel):
    supplier_id: str
    supplier_name: str
    overall_score: float
    rank: int
    strengths: List[str]
    improvement_areas: List[str]
    contract_recommendation: str

class SupplierPerformanceResponse(BaseModel):
    evaluation_period: str
    supplier_rankings: List[SupplierRanking]
    category_leaders: Dict[str, str]  # Category -> Best supplier
    risk_alerts: List[Dict[str, Any]]
    recommendations: List[str]

@app.post("/suppliers/performance-analysis", response_model=SupplierPerformanceResponse)
def analyze_supplier_performance(request: SupplierPerformanceRequest):
    """Analyze supplier performance and provide rankings"""
    try:
        rankings = []
        risk_alerts = []
        category_leaders = {}
        
        # Calculate overall scores and rank suppliers
        supplier_scores = []
        
        for supplier in request.suppliers:
            # Weighted scoring system
            weights = {
                "on_time_delivery": 0.25,
                "quality": 0.30,
                "cost": 0.20,
                "response_time": 0.10,
                "defect_rate": 0.15
            }
            
            # Normalize metrics (higher is better)
            on_time_score = supplier.on_time_delivery_rate
            quality_score = supplier.quality_score
            cost_score = max(0, 100 - (supplier.cost_competitiveness - 1.0) * 50)  # Lower cost is better
            response_score = max(0, 100 - supplier.response_time_hours * 2)  # Faster response is better
            defect_score = max(0, 100 - supplier.defect_rate * 100)  # Lower defect rate is better
            
            overall_score = (
                weights["on_time_delivery"] * on_time_score +
                weights["quality"] * quality_score +
                weights["cost"] * cost_score +
                weights["response_time"] * response_score +
                weights["defect_rate"] * defect_score
            )
            
            # Identify strengths and improvement areas
            strengths = []
            improvement_areas = []
            
            if supplier.on_time_delivery_rate >= 95:
                strengths.append("Excellent delivery performance")
            elif supplier.on_time_delivery_rate < 80:
                improvement_areas.append("Improve on-time delivery")
            
            if supplier.quality_score >= 90:
                strengths.append("High quality standards")
            elif supplier.quality_score < 75:
                improvement_areas.append("Address quality issues")
            
            if supplier.cost_competitiveness <= 1.05:
                strengths.append("Competitive pricing")
            elif supplier.cost_competitiveness > 1.20:
                improvement_areas.append("Cost reduction opportunities")
            
            if supplier.response_time_hours <= 4:
                strengths.append("Responsive communication")
            elif supplier.response_time_hours > 24:
                improvement_areas.append("Improve response times")
            
            if supplier.defect_rate <= 0.01:
                strengths.append("Low defect rate")
            elif supplier.defect_rate > 0.05:
                improvement_areas.append("Reduce defect rate")
            
            # Contract recommendations
            if overall_score >= 85:
                contract_rec = "PREFERRED - Consider long-term partnership"
            elif overall_score >= 70:
                contract_rec = "ACCEPTABLE - Monitor performance"
            elif overall_score >= 55:
                contract_rec = "PROBATION - Require improvement plan"
            else:
                contract_rec = "CONSIDER TERMINATION - Seek alternatives"
            
            # Risk alerts
            if supplier.on_time_delivery_rate < 70:
                risk_alerts.append({
                    "supplier": supplier.supplier_name,
                    "risk_type": "DELIVERY_RISK",
                    "severity": "HIGH",
                    "description": f"On-time delivery rate only {supplier.on_time_delivery_rate:.1f}%"
                })
            
            if supplier.total_orders_ytd > 0 and (supplier.total_value_ytd / supplier.total_orders_ytd) > 50000:
                if overall_score < 70:
                    risk_alerts.append({
                        "supplier": supplier.supplier_name,
                        "risk_type": "DEPENDENCY_RISK",
                        "severity": "MEDIUM",
                        "description": "High-value supplier with performance concerns"
                    })
            
            supplier_scores.append({
                "supplier": supplier,
                "score": overall_score,
                "strengths": strengths,
                "improvement_areas": improvement_areas,
                "contract_rec": contract_rec
            })
        
        # Sort by overall score (descending)
        supplier_scores.sort(key=lambda x: x["score"], reverse=True)
        
        # Create rankings
        for i, item in enumerate(supplier_scores, 1):
            rankings.append(SupplierRanking(
                supplier_id=item["supplier"].supplier_id,
                supplier_name=item["supplier"].supplier_name,
                overall_score=round(item["score"], 2),
                rank=i,
                strengths=item["strengths"],
                improvement_areas=item["improvement_areas"],
                contract_recommendation=item["contract_rec"]
            ))
        
        # Identify category leaders
        if rankings:
            category_leaders = {
                "overall_performance": rankings[0].supplier_name,
                "delivery_performance": max(request.suppliers, key=lambda s: s.on_time_delivery_rate).supplier_name,
                "quality_leader": max(request.suppliers, key=lambda s: s.quality_score).supplier_name,
                "cost_leader": min(request.suppliers, key=lambda s: s.cost_competitiveness).supplier_name
            }
        
        # Generate recommendations
        recommendations = []
        
        # Performance-based recommendations
        poor_performers = [r for r in rankings if r.overall_score < 60]
        if poor_performers:
            recommendations.append(f"Review contracts for {len(poor_performers)} underperforming suppliers")
        
        high_performers = [r for r in rankings if r.overall_score > 85]
        if high_performers:
            recommendations.append(f"Consider strategic partnerships with top {len(high_performers)} suppliers")
        
        # Risk-based recommendations
        delivery_risks = [r for r in risk_alerts if r["risk_type"] == "DELIVERY_RISK"]
        if delivery_risks:
            recommendations.append("Develop backup suppliers for delivery-risk suppliers")
        
        recommendations.extend([
            "Conduct quarterly business reviews with top 3 suppliers",
            "Implement supplier scorecards for continuous monitoring",
            "Negotiate volume discounts with high-performing suppliers"
        ])
        
        return SupplierPerformanceResponse(
            evaluation_period=request.evaluation_period,
            supplier_rankings=rankings,
            category_leaders=category_leaders,
            risk_alerts=risk_alerts,
            recommendations=recommendations
        )
        
    except Exception as e:
        logger.error(f"Error in supplier performance analysis: {str(e)}")
        raise HTTPException(status_code=500, detail="Supplier analysis failed")

# ============= PROCUREMENT OPTIMIZATION =============

class ProcurementRequest(BaseModel):
    item_category: ItemCategory
    annual_spend: float
    current_suppliers: int
    contracts_expiring_90_days: int
    price_volatility: float  # Standard deviation of price changes
    strategic_importance: str  # "LOW", "MEDIUM", "HIGH", "CRITICAL"

class ProcurementStrategy(BaseModel):
    category: ItemCategory
    recommended_strategy: str
    contract_structure: str
    supplier_strategy: str
    risk_mitigation: List[str]
    cost_savings_potential: float
    implementation_timeline: str

class ProcurementOptimizationRequest(BaseModel):
    categories: List[ProcurementRequest]
    budget_constraints: Optional[Dict[str, float]] = None

class ProcurementOptimizationResponse(BaseModel):
    strategies: List[ProcurementStrategy]
    total_savings_potential: float
    priority_categories: List[str]
    risk_assessment: Dict[str, str]
    action_plan: List[Dict[str, Any]]

@app.post("/procurement/optimize", response_model=ProcurementOptimizationResponse)
def optimize_procurement_strategy(request: ProcurementOptimizationRequest):
    """Generate optimal procurement strategies for different categories"""
    try:
        strategies = []
        total_savings = 0.0
        priority_categories = []
        risk_assessment = {}
        action_plan = []
        
        for category_req in request.categories:
            # Determine procurement strategy based on spend and importance
            spend_level = "HIGH" if category_req.annual_spend > 1000000 else "MEDIUM" if category_req.annual_spend > 100000 else "LOW"
            
            # Strategy matrix
            if category_req.strategic_importance == "CRITICAL":
                if spend_level == "HIGH":
                    strategy = "STRATEGIC_PARTNERSHIP"
                    contract_structure = "Long-term (3-5 years) with performance incentives"
                    supplier_strategy = "Dual sourcing with primary/secondary split (70/30)"
                elif spend_level == "MEDIUM":
                    strategy = "PREFERRED_SUPPLIER"
                    contract_structure = "Medium-term (2-3 years) with flexibility clauses"
                    supplier_strategy = "Primary supplier with backup option"
                else:
                    strategy = "MANAGED_SUPPLY"
                    contract_structure = "Annual contracts with auto-renewal"
                    supplier_strategy = "Single reliable supplier"
                    
            elif category_req.strategic_importance == "HIGH":
                if spend_level == "HIGH":
                    strategy = "COMPETITIVE_SOURCING"
                    contract_structure = "Multi-year with volume discounts"
                    supplier_strategy = "2-3 qualified suppliers with regular competition"
                else:
                    strategy = "CATEGORY_MANAGEMENT"
                    contract_structure = "Annual contracts with performance metrics"
                    supplier_strategy = "Primary supplier with annual review"
                    
            else:  # MEDIUM or LOW importance
                if spend_level == "HIGH":
                    strategy = "LEVERAGE_BUYING"
                    contract_structure = "Volume-based pricing with market adjustments"
                    supplier_strategy = "Competitive bidding every 2 years"
                else:
                    strategy = "TRANSACTIONAL"
                    contract_structure = "Spot buying or short-term contracts"
                    supplier_strategy = "Multiple suppliers for price competition"
            
            # Risk mitigation strategies
            risk_mitigation = []
            if category_req.price_volatility > 0.2:  # High price volatility
                risk_mitigation.extend([
                    "Implement price escalation clauses",
                    "Consider hedging strategies for volatile commodities",
                    "Establish strategic inventory buffers"
                ])
            
            if category_req.current_suppliers <= 1:
                risk_mitigation.append("Develop alternate suppliers to reduce dependency risk")
            
            if category_req.contracts_expiring_90_days > 0:
                risk_mitigation.append("Prioritize contract renewals to avoid supply disruption")
            
            risk_mitigation.extend([
                "Regular supplier financial health assessments",
                "Implement supplier diversity programs",
                "Establish emergency procurement procedures"
            ])
            
            # Cost savings potential calculation
            if strategy == "STRATEGIC_PARTNERSHIP":
                savings_rate = 0.15  # 15% savings through partnership
            elif strategy == "COMPETITIVE_SOURCING":
                savings_rate = 0.12  # 12% through competition
            elif strategy == "LEVERAGE_BUYING":
                savings_rate = 0.10  # 10% through volume
            elif strategy == "CATEGORY_MANAGEMENT":
                savings_rate = 0.08  # 8% through management
            else:
                savings_rate = 0.05  # 5% basic savings
            
            cost_savings = category_req.annual_spend * savings_rate
            total_savings += cost_savings
            
            # Implementation timeline
            if category_req.strategic_importance == "CRITICAL":
                timeline = "6-12 months (phased implementation)"
            elif spend_level == "HIGH":
                timeline = "3-6 months"
            else:
                timeline = "1-3 months"
            
            strategies.append(ProcurementStrategy(
                category=category_req.item_category,
                recommended_strategy=strategy,
                contract_structure=contract_structure,
                supplier_strategy=supplier_strategy,
                risk_mitigation=risk_mitigation,
                cost_savings_potential=round(cost_savings, 2),
                implementation_timeline=timeline
            ))
            
            # Priority assessment
            priority_score = 0
            if category_req.strategic_importance == "CRITICAL":
                priority_score += 40
            elif category_req.strategic_importance == "HIGH":
                priority_score += 25
            
            if spend_level == "HIGH":
                priority_score += 30
            elif spend_level == "MEDIUM":
                priority_score += 15
            
            if category_req.contracts_expiring_90_days > 0:
                priority_score += 20
            
            if category_req.price_volatility > 0.2:
                priority_score += 10
            
            if priority_score >= 50:
                priority_categories.append(category_req.item_category.value)
                
                # Add to action plan
                action_plan.append({
                    "category": category_req.item_category.value,
                    "priority": "HIGH" if priority_score >= 70 else "MEDIUM",
                    "action": f"Implement {strategy} strategy",
                    "timeline": timeline,
                    "owner": "Procurement Team",
                    "savings_target": cost_savings
                })
            
            # Risk assessment
            if category_req.current_suppliers <= 1 and category_req.strategic_importance == "CRITICAL":
                risk_assessment[category_req.item_category.value] = "HIGH - Single source dependency"
            elif category_req.price_volatility > 0.3:
                risk_assessment[category_req.item_category.value] = "MEDIUM - Price volatility"
            elif category_req.contracts_expiring_90_days > 0:
                risk_assessment[category_req.item_category.value] = "MEDIUM - Contract expiry"
            else:
                risk_assessment[category_req.item_category.value] = "LOW - Manageable risks"
        
        # Sort action plan by priority and savings potential
        action_plan.sort(key=lambda x: (x["priority"] == "HIGH", x["savings_target"]), reverse=True)
        
        return ProcurementOptimizationResponse(
            strategies=strategies,
            total_savings_potential=round(total_savings, 2),
            priority_categories=priority_categories,
            risk_assessment=risk_assessment,
            action_plan=action_plan
        )
        
    except Exception as e:
        logger.error(f"Error in procurement optimization: {str(e)}")
        raise HTTPException(status_code=500, detail="Procurement optimization failed")

# ============= SUPPLY CHAIN DASHBOARD =============

@app.get("/dashboard/supply-chain-metrics")
async def get_supply_chain_metrics():
    """Get comprehensive supply chain metrics for dashboard"""
    try:
        # This would typically pull real-time data from inventory systems
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "inventory_metrics": {
                "total_inventory_value": 4200000.0,
                "inventory_turnover_rate": 8.2,
                "stockout_incidents": 3,
                "overstock_value": 125000.0,
                "expiring_inventory_30_days": 85000.0,
                "fill_rate": 97.8
            },
            "supplier_performance": {
                "average_on_time_delivery": 92.5,
                "quality_score_average": 88.7,
                "supplier_defect_rate": 1.2,
                "cost_competitiveness_index": 1.08,
                "active_suppliers": 247,
                "preferred_suppliers": 45
            },
            "procurement_efficiency": {
                "purchase_order_cycle_time": 3.2,
                "contract_compliance_rate": 94.1,
                "cost_savings_ytd": 1250000.0,
                "emergency_purchases_rate": 2.8,
                "supplier_diversity_score": 78.5,
                "procurement_roi": 12.8
            },
            "operational_alerts": {
                "critical_stockouts": 1,
                "low_stock_alerts": 15,
                "quality_issues": 2,
                "delivery_delays": 4,
                "contract_expirations_30_days": 8,
                "price_volatility_alerts": 3
            },
            "cost_optimization": {
                "annual_savings_target": 2500000.0,
                "ytd_savings_achieved": 1250000.0,
                "savings_rate": 50.0,
                "top_savings_category": "Pharmaceuticals",
                "negotiation_pipeline_value": 850000.0
            }
        }
        
        return metrics
        
    except Exception as e:
        logger.error(f"Error generating supply chain metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Supply chain metrics generation failed")

# ============= AUTOMATED REORDER SYSTEM =============

class AutoReorderConfig(BaseModel):
    item_id: str
    enable_auto_reorder: bool
    min_stock_threshold: int
    max_stock_limit: int
    preferred_supplier: str
    reorder_quantity: int
    approval_required: bool = False
    budget_limit: float = 10000.0

class AutoReorderRequest(BaseModel):
    configurations: List[AutoReorderConfig]

class AutoReorderResponse(BaseModel):
    configured_items: int
    auto_orders_generated: List[Dict[str, Any]]
    approval_required_orders: List[Dict[str, Any]]
    configuration_errors: List[str]
    estimated_monthly_orders: int

@app.post("/inventory/configure-auto-reorder", response_model=AutoReorderResponse)
def configure_auto_reorder(request: AutoReorderRequest):
    """Configure automated reordering system"""
    try:
        configured_items = 0
        auto_orders = []
        approval_orders = []
        errors = []
        
        for config in request.configurations:
            try:
                # Validate configuration
                if config.min_stock_threshold >= config.max_stock_limit:
                    errors.append(f"{config.item_id}: Min threshold must be less than max limit")
                    continue
                
                if config.reorder_quantity <= 0:
                    errors.append(f"{config.item_id}: Reorder quantity must be positive")
                    continue
                
                configured_items += 1
                
                # Simulate order generation (in production, this would check current stock)
                current_stock = np.random.randint(0, config.max_stock_limit + 50)  # Simulate current stock
                
                if current_stock <= config.min_stock_threshold:
                    order_value = config.reorder_quantity * np.random.uniform(10, 100)  # Simulate unit cost
                    
                    order_details = {
                        "item_id": config.item_id,
                        "current_stock": current_stock,
                        "reorder_quantity": config.reorder_quantity,
                        "supplier": config.preferred_supplier,
                        "estimated_cost": round(order_value, 2),
                        "urgency": "HIGH" if current_stock == 0 else "MEDIUM",
                        "generated_at": datetime.now().isoformat()
                    }
                    
                    if config.approval_required or order_value > config.budget_limit:
                        approval_orders.append(order_details)
                    else:
                        auto_orders.append(order_details)
                        
            except Exception as e:
                errors.append(f"{config.item_id}: Configuration error - {str(e)}")
        
        # Estimate monthly orders based on current configuration
        estimated_monthly = len([c for c in request.configurations if c.enable_auto_reorder]) * 2
        
        return AutoReorderResponse(
            configured_items=configured_items,
            auto_orders_generated=auto_orders,
            approval_required_orders=approval_orders,
            configuration_errors=errors,
            estimated_monthly_orders=estimated_monthly
        )
        
    except Exception as e:
        logger.error(f"Error configuring auto-reorder: {str(e)}")
        raise HTTPException(status_code=500, detail="Auto-reorder configuration failed")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8085)
