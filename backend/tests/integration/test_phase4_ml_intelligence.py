def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA ML",
            "organization_slug": "mh-sdma-ml",
            "region_code": "IN-MH",
            "email": "ml@mhsdma.gov.in",
            "full_name": "ML Lead",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_impact_assessment_and_demand_forecasting_models(client):
    headers = _auth_headers(client)

    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=headers)
    assert seed.status_code == 200
    inc_id = seed.json()["incident_id"]

    # 1. Run spatial impact assessment
    impact = client.post(f"/api/v1/impact/incidents/{inc_id}/assess", headers=headers)
    assert impact.status_code == 200
    assessments = impact.json()
    assert len(assessments) == 4
    assert all(a["affected_population"] > 0 for a in assessments)
    assert all(a["data_quality_flag"] == "synthetic_demo" for a in assessments)

    # 2. Run transparent baseline demand forecast
    fc_base = client.post(
        f"/api/v1/demand/incidents/{inc_id}/forecast",
        headers=headers,
        json={"model_type": "baseline", "horizon_days": 3},
    )
    assert fc_base.status_code == 200
    base_items = fc_base.json()
    assert len(base_items) == 20  # 4 areas x 5 commodities
    assert all(i["forecast_type"] == "baseline" for i in base_items)
    assert all(i["quantity_required"] > 0 for i in base_items)

    # 3. Run XGBoost demand forecast & verify metrics endpoint
    fc_xgb = client.post(
        f"/api/v1/demand/incidents/{inc_id}/forecast",
        headers=headers,
        json={"model_type": "xgboost", "horizon_days": 3},
    )
    assert fc_xgb.status_code == 200
    xgb_items = fc_xgb.json()
    assert len(xgb_items) == 20
    assert all(i["forecast_type"] == "ml_xgboost" for i in xgb_items)

    metrics = client.get("/api/v1/demand/models/metrics", headers=headers)
    assert metrics.status_code == 200
    assert any(m["model_type"] == "xgboost" and m["mae"] >= 0 for m in metrics.json())
