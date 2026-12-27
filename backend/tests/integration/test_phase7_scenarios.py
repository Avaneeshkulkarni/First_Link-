def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA Sim",
            "organization_slug": "mh-sdma-sim",
            "region_code": "IN-MH",
            "email": "sim@mhsdma.gov.in",
            "full_name": "Sim Officer",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_isolated_scenario_simulation_does_not_mutate_live_inventory(client):
    headers = _auth_headers(client)

    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=headers)
    assert seed.status_code == 200
    inc_id = seed.json()["incident_id"]

    # Generate baseline demand forecasts
    fc = client.post(
        f"/api/v1/demand/incidents/{inc_id}/forecast",
        headers=headers,
        json={"model_type": "baseline", "horizon_days": 3},
    )
    assert fc.status_code == 200

    # Snapshot live inventory before simulation
    inv_before = client.get("/api/v1/inventory", headers=headers).json()
    total_avail_before = sum(i["quantity_available"] for i in inv_before)

    # Run isolated simulation: 30% stock loss + bridge closure + 1.3x severity
    sim = client.post(
        f"/api/v1/scenarios/incidents/{inc_id}/simulate",
        headers=headers,
        json={
            "name": "30% Stock Loss + Miraj Link Closure",
            "closed_road_names": ["Miraj-Shirol Link Road"],
            "warehouse_stock_loss_pct": 30.0,
            "demand_multiplier": 1.3,
            "shelter_full_extra_tents": 250,
        },
    )
    assert sim.status_code == 201, sim.text
    metrics = sim.json()["comparison_metrics_json"]
    assert metrics["simulated_fulfillment_pct"] < metrics["baseline_fulfillment_pct"]
    assert metrics["simulated_unmet_critical"] > metrics["baseline_unmet_critical"]

    # Verify live inventory is 100% untouched!
    inv_after = client.get("/api/v1/inventory", headers=headers).json()
    total_avail_after = sum(i["quantity_available"] for i in inv_after)
    assert total_avail_after == total_avail_before
