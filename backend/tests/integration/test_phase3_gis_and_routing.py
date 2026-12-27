def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA",
            "organization_slug": "mh-sdma-gis",
            "region_code": "IN-MH",
            "email": "gis@mhsdma.gov.in",
            "full_name": "GIS Lead",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_maharashtra_flood_layers_accessibility_and_detour_routing(client):
    headers = _auth_headers(client)

    # 1. Seed Maharashtra flood scenario
    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=headers)
    assert seed.status_code == 200
    seed_body = seed.json()
    assert seed_body["data_origin"] == "synthetic_demo"
    assert seed_body["areas_created"] == 4
    assert seed_body["roads_created"] == 4
    inc_id = seed_body["incident_id"]

    # 2. Verify GeoJSON layers separate observed vs predicted flood
    layers = client.get(f"/api/v1/geospatial/incidents/{inc_id}/layers", headers=headers)
    assert layers.status_code == 200
    layer_body = layers.json()
    assert len(layer_body["observed_flood"]["features"]) == 1
    assert len(layer_body["predicted_flood"]["features"]) == 1
    assert layer_body["observed_flood"]["features"][0]["properties"]["data_origin"] == "synthetic_demo"
    assert len(layer_body["warehouses"]["features"]) == 2

    # 3. Verify road accessibility detects submerged bridge
    acc = client.get(f"/api/v1/geospatial/incidents/{inc_id}/roads/accessibility", headers=headers)
    assert acc.status_code == 200
    by_name = {r["name"]: r for r in acc.json()}
    assert by_name["Shirol Panchganga Bridge"]["is_accessible"] is False
    assert by_name["Shirol Panchganga Bridge"]["observed_flood_depth_m"] == 1.35
    assert by_name["NH-48 Kolhapur-Hatkanangale"]["is_accessible"] is True

    # 4. Verify NetworkX detours around blocked bridge via Miraj (Sangli)
    route = client.get(
        f"/api/v1/geospatial/incidents/{inc_id}/route",
        headers=headers,
        params={"origin_node": "WH-KOP-01", "target_node": "Shirol"},
    )
    assert route.status_code == 200
    route_body = route.json()
    assert route_body["reachable"] is True
    assert route_body["path"] == ["WH-KOP-01", "Hatkanangale", "Miraj (Sangli)", "Shirol"]

    # 5. Verify data-source registry
    sources = client.get("/api/v1/geospatial/data-sources", headers=headers)
    assert sources.status_code == 200
    source_names = {s["name"] for s in sources.json()}
    assert {"OpenStreetMap", "WorldPop", "NASA GPM IMERG", "IMD", "CWC"}.issubset(source_names)
