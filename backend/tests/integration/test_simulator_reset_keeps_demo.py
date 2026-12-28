def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Reset Test Org",
            "organization_slug": "reset-test-org",
            "region_code": "IN-MH",
            "email": "reset@mhsdma.gov.in",
            "full_name": "Reset Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_simulator_reset_deletes_sim_records_and_areas_but_keeps_maharashtra_demo(client):
    headers = _auth_headers(client)

    # 1. Seed Maharashtra demo (4 areas + 1 demo incident)
    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=headers)
    assert seed.status_code == 200
    demo_inc_id = seed.json()["incident_id"]

    # 2. Trigger simulated flood (creates 1 sim region + 1 sim area + 1 sim incident)
    sim = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "flood", "region_name": "Sim Reset Basin"},
    )
    assert sim.status_code == 200
    areas_before = client.get("/api/v1/geospatial/areas", headers=headers).json()
    assert any(a["name"] == "Sim Reset Basin Zone" for a in areas_before)

    # 3. Reset simulation
    rst = client.post("/api/v1/monitoring/simulate/reset", headers=headers)
    assert rst.status_code == 200
    body = rst.json()
    assert body["simulated_incidents_removed"] == 1
    assert body["simulated_areas_removed"] == 1

    # 4. Verify Maharashtra demo incident and its 4 areas are still intact!
    incs = client.get("/api/v1/incidents", headers=headers).json()["items"]
    assert len(incs) == 1
    assert incs[0]["id"] == demo_inc_id

    areas_after = client.get("/api/v1/geospatial/areas", headers=headers).json()
    area_names = {a["name"] for a in areas_after}
    assert "Sim Reset Basin Zone" not in area_names
    assert {"Karvir (Kolhapur)", "Shirol", "Hatkanangale", "Miraj (Sangli)"}.issubset(area_names)
