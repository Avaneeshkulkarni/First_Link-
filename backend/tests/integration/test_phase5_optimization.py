def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA Opt",
            "organization_slug": "mh-sdma-opt",
            "region_code": "IN-MH",
            "email": "opt@mhsdma.gov.in",
            "full_name": "Opt Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_ortools_optimization_constraints_comparison_and_approval(client):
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

    # Run OR-Tools dynamic optimization
    opt = client.post(
        f"/api/v1/optimization/incidents/{inc_id}/optimize",
        headers=headers,
        json={"mode": "ortools"},
    )
    assert opt.status_code == 201, opt.text
    plan = opt.json()
    assert plan["optimizer_mode"] == "ortools"
    assert len(plan["allocations"]) > 0
    assert plan["status"] == "draft"
    # Since Kolhapur+Pune have finite stock (< massive regional demand), unmet critical demand is reported
    assert plan["is_feasible"] is False
    assert plan["infeasibility_reason"] is not None

    # Verify 4-strategy comparison
    comp = client.post(f"/api/v1/optimization/incidents/{inc_id}/compare", headers=headers)
    assert comp.status_code == 200
    modes = [c["mode"] for c in comp.json()]
    assert modes == ["nearest", "priority", "static", "ortools"]

    # Submit and approve plan
    sub = client.post(f"/api/v1/approvals/{plan['id']}/submit", headers=headers)
    assert sub.status_code == 201
    assert sub.json()["decision"] == "pending"

    app_resp = client.post(
        f"/api/v1/approvals/{plan['id']}/approve",
        headers=headers,
        json={"comments": "Verified and approved for dispatch"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["decision"] == "approved"

    fetched = client.get(f"/api/v1/logistics/plans/{plan['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "approved"
