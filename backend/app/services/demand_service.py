from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.disaster_modules.registry import registry
from app.ml.demand.baseline import compute_baseline_demand
from app.ml.demand.gbm_forecaster import GBMDemandForecaster
from app.models.incident import Incident
from app.models.intelligence import DemandForecast, ImpactAssessment
from app.models.logistics import Commodity
from app.services.impact_service import run_spatial_impact_assessment

_MODEL_METRICS_CACHE: dict[str, dict] = {}


def generate_demand_forecasts(
    db: Session,
    incident: Incident,
    model_type: str = "baseline",
    horizon_days: int = 3,
) -> list[DemandForecast]:
    assessments = db.scalars(
        select(ImpactAssessment)
        .options(joinedload(ImpactAssessment.area))
        .where(ImpactAssessment.incident_id == incident.id)
    ).all()
    if not assessments:
        assessments = run_spatial_impact_assessment(db, incident)

    commodities = db.scalars(select(Commodity)).all()
    if not commodities:
        return []

    mod = registry.get(incident.disaster_type)
    modifiers = mod.get_demand_modifiers(incident.severity) if mod else {}
    sev_mult = {"low": 0.6, "moderate": 1.0, "high": 1.35, "critical": 1.75}.get(incident.severity, 1.0)

    forecaster = None
    forecast_label = "baseline"
    run_id = "baseline-v1"
    if model_type in ("xgboost", "lightgbm"):
        forecaster = GBMDemandForecaster(model_type=model_type)
        metrics = forecaster.train_and_evaluate()
        _MODEL_METRICS_CACHE[model_type] = metrics
        forecast_label = f"ml_{model_type}"
        run_id = forecaster.run_id

    db.execute(delete(DemandForecast).where(DemandForecast.incident_id == incident.id))
    forecasts: list[DemandForecast] = []

    for assessment in assessments:
        for comm in commodities:
            cat_mod = modifiers.get(comm.category, sev_mult)
            if forecaster is not None:
                qty, low, high = forecaster.predict(
                    assessment.affected_population,
                    assessment.high_risk_population,
                    cat_mod,
                    horizon_days,
                    comm.category,
                )
                priority = min(
                    round(0.4 + (assessment.high_risk_population / max(assessment.affected_population, 1)) * 0.5, 2),
                    1.0,
                )
            else:
                res = compute_baseline_demand(
                    assessment.affected_population,
                    assessment.high_risk_population,
                    comm.category,
                    cat_mod,
                    horizon_days,
                )
                qty, low, high, priority = res.quantity, res.low, res.high, res.priority_score

            rec = DemandForecast(
                incident_id=incident.id,
                area_id=assessment.area_id,
                commodity_id=comm.id,
                forecast_type=forecast_label,
                quantity_required=qty,
                unit=comm.unit,
                priority_score=priority,
                confidence_interval_low=low,
                confidence_interval_high=high,
                model_run_id=run_id,
            )
            db.add(rec)
            forecasts.append(rec)

    db.commit()
    for f in forecasts:
        db.refresh(f)
    return forecasts


def get_cached_model_metrics() -> list[dict]:
    return list(_MODEL_METRICS_CACHE.values())
