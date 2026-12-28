from datetime import UTC, datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.intelligence import Alert, EnvironmentalObservation, MonitoredRegion, RiskAssessment


def _latest_metrics(db: Session, region_id, is_simulated: bool | None = None) -> dict[str, float]:
    q = select(EnvironmentalObservation).where(EnvironmentalObservation.region_id == region_id)
    if is_simulated is not None:
        q = q.where(EnvironmentalObservation.is_simulated == is_simulated)
    rows = db.scalars(q.order_by(EnvironmentalObservation.observed_at.desc())).all()
    latest: dict[str, float] = {}
    for r in rows:
        if r.metric_name not in latest:
            latest[r.metric_name] = r.metric_value
    return latest


def _score_to_level(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "moderate"
    return "low"


def _emit_alert_if_not_duplicate(
    db: Session,
    region: MonitoredRegion,
    severity: str,
    alert_type: str,
    message: str,
    metric_value: float,
    threshold_value: float,
    is_simulated: bool,
) -> bool:
    cooldown = datetime.now(UTC) - timedelta(minutes=60)
    dkey = f"{region.id}:{alert_type}:{severity}:{'sim' if is_simulated else 'live'}"
    recent = db.scalar(
        select(Alert.id).where(
            Alert.dedupe_key == dkey,
            Alert.triggered_at >= cooldown,
        )
    )
    if recent:
        return False

    db.add(
        Alert(
            organization_id=region.organization_id,
            incident_id=region.active_incident_id,
            region_id=region.id,
            severity=severity,
            alert_type=alert_type,
            message=message,
            metric_value=metric_value,
            threshold_value=threshold_value,
            is_simulated=is_simulated,
            dedupe_key=dkey,
        )
    )
    return True


def evaluate_region_risks(
    db: Session, region: MonitoredRegion, is_simulated: bool = False
) -> list[RiskAssessment]:
    """Evaluate 6 distinct hazard methodologies for a MonitoredRegion and update disaster state."""
    m = _latest_metrics(db, region.id, is_simulated=is_simulated if is_simulated else None)
    if not m:
        return []

    r1h = m.get("precipitation_1h_mm", 0.0)
    r24h = m.get("precipitation_24h_mm", 0.0)
    r72h = m.get("precipitation_72h_mm", 0.0)
    rf24 = m.get("forecast_precip_24h_mm", 0.0)
    wind = m.get("wind_speed_kmh", 0.0)
    gusts = m.get("wind_gusts_kmh", 0.0)
    press = m.get("surface_pressure_hpa", 1013.0)
    tmax = m.get("temperature_max_c", 28.0)
    app_max = m.get("apparent_temp_max_c", 28.0)
    soil = m.get("soil_moisture_m3m3", 0.25)
    q_cur = m.get("river_discharge_m3s", 0.0)
    q_mean = max(m.get("river_discharge_mean_m3s", 1.0), 1.0)
    q_ratio = q_cur / q_mean if q_cur > 0 else 0.0

    assessments_spec = []

    # 1. Floods: requires combined basin accumulation + river discharge (never labels flooded from rain alone)
    flood_score = min(100.0, (r24h / 120.0) * 30.0 + (r72h / 220.0) * 25.0 + (rf24 / 100.0) * 15.0 + min(q_ratio / 3.0, 1.0) * 30.0)
    flood_factors = [
        f"24h rain: {r24h:.1f}mm",
        f"72h rain: {r72h:.1f}mm",
        f"24h forecast: {rf24:.1f}mm",
        f"GloFAS discharge ratio: {q_ratio:.2f}x mean",
    ]
    assessments_spec.append((
        "flood",
        flood_score,
        "model_predicted_risk",
        flood_factors,
        "High rainfall without river-gauge exceedance indicates pluvial risk, not confirmed riverine inundation.",
        ["Monitor river gauge trends", "Pre-position rescue boats & water pumps"] if flood_score >= 50 else ["Continue routine basin monitoring"],
    ))

    # 2. Extreme Rainfall: IMD cloudburst / heavy rainfall criteria
    rain_score = min(100.0, (r1h / 50.0) * 45.0 + (r24h / 115.0) * 35.0 + (rf24 / 100.0) * 20.0)
    assessments_spec.append((
        "extreme_rainfall",
        rain_score,
        "observed" if r1h >= 25.0 or r24h >= 64.5 else "forecast",
        [f"1h intensity: {r1h:.1f}mm/h", f"24h sum: {r24h:.1f}mm", f"Forecast 24h: {rf24:.1f}mm"],
        "Point-coordinate precipitation may not capture localized convective cells.",
        ["Issue urban drainage/underpass advisory"] if rain_score >= 50 else ["Standard weather watch"],
    ))

    # 3. Cyclones: wind, gusts, pressure drop, coastal exposure
    press_drop = max(0.0, 1008.0 - press)
    coastal_bonus = 15.0 if region.is_coastal else 0.0
    cyclone_score = min(100.0, (wind / 90.0) * 35.0 + (gusts / 120.0) * 30.0 + (press_drop / 25.0) * 20.0 + (coastal_bonus if wind >= 40 else 0.0))
    assessments_spec.append((
        "cyclone",
        cyclone_score,
        "observed" if wind >= 62.0 else "model_predicted_risk",
        [f"Wind: {wind:.1f} km/h", f"Gusts: {gusts:.1f} km/h", f"Pressure: {press:.1f} hPa", f"Coastal: {region.is_coastal}"],
        "Track & landfall cone require official IMD/JTWC cyclone bulletins.",
        ["Activate coastal shelter readiness & fisherman warnings"] if cyclone_score >= 50 else ["Routine synoptic monitoring"],
    ))

    # 4. Landslides: antecedent 72h rainfall + 1h trigger + terrain slope + soil saturation
    ls_score = min(100.0, ((r72h / 180.0) * 35.0 + (r1h / 40.0) * 25.0 + min(soil / 0.45, 1.0) * 20.0) * (0.5 + region.slope_susceptibility))
    assessments_spec.append((
        "landslide",
        ls_score,
        "model_predicted_risk",
        [f"72h antecedent rain: {r72h:.1f}mm", f"Soil moisture: {soil:.2f} m³/m³", f"Slope susceptibility: {region.slope_susceptibility:.2f}"],
        "Regional slope index is coarse; site-specific geotechnical surveys are required.",
        ["Restrict ghat/hill road traffic & inspect slopes"] if ls_score >= 50 else ["Monitor soil saturation"],
    ))

    # 5. Heatwaves: IMD plains (>=40C) / coastal (>=37C) + apparent heat index
    thresh_c = 37.0 if region.is_coastal else 40.0
    heat_score = min(100.0, max(0.0, (tmax - (thresh_c - 5.0)) / 10.0) * 60.0 + max(0.0, (app_max - 36.0) / 12.0) * 40.0)
    assessments_spec.append((
        "heatwave",
        heat_score,
        "observed" if tmax >= thresh_c else "model_predicted_risk",
        [f"Max Temp: {tmax:.1f}°C (threshold {thresh_c}°C)", f"Heat Index: {app_max:.1f}°C"],
        "Urban heat-island effects can raise local street temperatures above gridded estimates.",
        ["Open cooling centers & issue afternoon outdoor work advisory"] if heat_score >= 50 else ["Routine thermal monitoring"],
    ))

    # 6. Droughts: soil moisture deficit + multi-day dry spell + elevated temperature
    dry_rain_deficit = max(0.0, 1.0 - (r72h + rf24) / 15.0)
    soil_deficit = max(0.0, (0.22 - soil) / 0.17)
    drought_score = min(100.0, soil_deficit * 55.0 + dry_rain_deficit * 30.0 + (15.0 if tmax >= 35.0 else 0.0))
    assessments_spec.append((
        "drought",
        drought_score,
        "model_predicted_risk",
        [f"Soil moisture: {soil:.2f} m³/m³", f"72h+24h rain: {r72h + rf24:.1f}mm", f"Max Temp: {tmax:.1f}°C"],
        "True meteorological/agricultural drought requires 30-90 day SPI/NDVI anomalies.",
        ["Assess reservoir storage & rural drinking water tankers"] if drought_score >= 50 else ["Routine moisture tracking"],
    ))

    # Previous scores for trend detection
    prev_rows = db.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.region_id == region.id, RiskAssessment.is_simulated == is_simulated)
        .order_by(RiskAssessment.assessed_at.desc())
    ).all()
    prev_by_hazard = {}
    for pr in prev_rows:
        if pr.hazard_type not in prev_by_hazard:
            prev_by_hazard[pr.hazard_type] = pr.risk_score

    created: list[RiskAssessment] = []
    max_score = 0.0
    for h_type, score, classification, factors, limitations, actions in assessments_spec:
        score = round(score, 1)
        max_score = max(max_score, score)
        level = _score_to_level(score)
        prev_score = prev_by_hazard.get(h_type, score)
        if score - prev_score >= 8.0:
            trend = "deteriorating"
        elif prev_score - score >= 8.0:
            trend = "improving"
        else:
            trend = "stable"

        developing = (trend == "deteriorating" and score >= 35.0) or score >= 50.0
        rec = RiskAssessment(
            organization_id=region.organization_id,
            region_id=region.id,
            hazard_type=h_type,
            risk_level=level,
            risk_score=score,
            trend=trend,
            is_developing_threat=developing,
            classification=classification,
            contributing_factors=factors,
            limitations=limitations,
            recommended_actions=actions,
            is_simulated=is_simulated,
        )
        db.add(rec)
        created.append(rec)

        if score >= 50.0:
            _emit_alert_if_not_duplicate(
                db,
                region,
                "critical" if score >= 75.0 else "warning",
                f"{h_type}_risk",
                f"{region.name}: {h_type.replace('_', ' ').title()} risk is {level.upper()} (score {score}/100)",
                score,
                50.0,
                is_simulated,
            )

    # State transitions: NORMAL <-> WARNING; ACTIVE_INCIDENT / RECOVERY managed via incident lifecycle
    if region.active_incident_id:
        inc = db.scalar(select(Incident).where(Incident.id == region.active_incident_id))
        if inc and inc.status == "closed":
            region.disaster_state = "RECOVERY"
        else:
            region.disaster_state = "ACTIVE_INCIDENT"
    else:
        if max_score >= 50.0:
            region.disaster_state = "WARNING"
        elif region.disaster_state != "RECOVERY":
            region.disaster_state = "NORMAL"

    db.commit()
    for r in created:
        db.refresh(r)
    return created
