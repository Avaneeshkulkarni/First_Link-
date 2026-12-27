def _register_and_headers(client, slug="mh-sdma", email="cmd@mhsdma.gov.in"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "region_code": "IN-MH",
            "email": email,
            "full_name": "Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_disaster_modules_incidents_and_field_reports(client):
    headers = _register_and_headers(client)

    # 1. Disaster modules registry
    mods = client.get("/api/v1/disaster-modules", headers=headers)
    assert mods.status_code == 200
    by_type = {m["disaster_type"]: m["status"] for m in mods.json()}
    assert by_type["flood"] == "active"
    assert by_type["cyclone"] == "planned"
    assert by_type["earthquake"] == "planned"
    assert by_type["wildfire"] == "planned"

    # 2. Create area & incident, then link
    area_resp = client.post(
        "/api/v1/geospatial/areas",
        headers=headers,
        json={
            "name": "Shirol Taluka",
            "admin_level": "taluka",
            "population": 391000,
            "households": 82000,
            "vulnerable_population": 45000,
            "centroid_lat": 16.74,
            "centroid_lon": 74.60,
        },
    )
    assert area_resp.status_code == 201
    area_id = area_resp.json()["id"]

    inc_resp = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "disaster_type": "flood",
            "title": "Kolhapur Krishna-Panchganga Flood",
            "region_name": "Kolhapur, Maharashtra",
            "severity": "critical",
            "description": "Heavy monsoon discharge",
        },
    )
    assert inc_resp.status_code == 201
    inc_id = inc_resp.json()["id"]

    link_resp = client.post(
        f"/api/v1/incidents/{inc_id}/areas",
        headers=headers,
        json={"area_id": area_id, "impact_status": "high_risk", "observed_severity": "critical"},
    )
    assert link_resp.status_code == 201
    assert link_resp.json()["area"]["name"] == "Shirol Taluka"

    # 3. Field report submission & verification
    fr_resp = client.post(
        "/api/v1/incidents/field-reports",
        headers=headers,
        json={
            "incident_id": inc_id,
            "area_id": area_id,
            "title": "Bridge submerged near Kurundwad",
            "description": "Water level 1.4m above deck",
            "report_type": "road_closure",
            "urgency": "critical",
        },
    )
    assert fr_resp.status_code == 201
    fr_id = fr_resp.json()["id"]
    assert fr_resp.json()["verification_status"] == "pending"

    verify_resp = client.patch(
        f"/api/v1/incidents/field-reports/{fr_id}/verify",
        headers=headers,
        json={"verification_status": "verified"},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["verification_status"] == "verified"


def test_warehouses_inventory_negative_prevention_and_vehicles(client):
    headers = _register_and_headers(client, slug="pune-dm", email="ops@punedm.gov.in")

    # 1. Warehouse & Commodity
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={
            "name": "Pune Central Depot",
            "code": "WH-PNQ-01",
            "capacity_tons": 800,
            "lat": 18.5204,
            "lon": 73.8567,
        },
    )
    assert wh.status_code == 201
    wh_id = wh.json()["id"]

    com = client.post(
        "/api/v1/inventory/commodities",
        headers=headers,
        json={
            "code": "WATER-20L",
            "name": "Drinking Water Jerrycan (20L)",
            "category": "water",
            "unit": "can",
            "weight_kg_per_unit": 20.0,
            "volume_m3_per_unit": 0.025,
            "is_critical": True,
        },
    )
    assert com.status_code == 201
    com_id = com.json()["id"]

    # 2. Inbound 100 units
    tx_in = client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={
            "warehouse_id": wh_id,
            "commodity_id": com_id,
            "tx_type": "inbound",
            "quantity": 100,
            "notes": "Initial prepositioned stock",
        },
    )
    assert tx_in.status_code == 201
    assert tx_in.json()["balance_after"] == 100

    # 3. Reserve 40 units -> available=60, reserved=40
    tx_res = client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={
            "warehouse_id": wh_id,
            "commodity_id": com_id,
            "tx_type": "reserve",
            "quantity": 40,
        },
    )
    assert tx_res.status_code == 201
    assert tx_res.json()["balance_after"] == 60

    # 4. Attempt outbound 70 units -> MUST FAIL with INSUFFICIENT_INVENTORY
    tx_fail = client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={
            "warehouse_id": wh_id,
            "commodity_id": com_id,
            "tx_type": "outbound",
            "quantity": 70,
        },
    )
    assert tx_fail.status_code == 400
    assert tx_fail.json()["error"]["code"] == "INSUFFICIENT_INVENTORY"

    # 5. Release 20 units -> available=80, then outbound 50 -> available=30
    assert (
        client.post(
            "/api/v1/inventory/transactions",
            headers=headers,
            json={"warehouse_id": wh_id, "commodity_id": com_id, "tx_type": "release", "quantity": 20},
        ).status_code
        == 201
    )
    tx_out = client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={"warehouse_id": wh_id, "commodity_id": com_id, "tx_type": "outbound", "quantity": 50},
    )
    assert tx_out.status_code == 201
    assert tx_out.json()["balance_after"] == 30

    # 6. Vehicle registration & status update
    veh = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "warehouse_id": wh_id,
            "registration_no": "MH-12-DM-9001",
            "vehicle_type": "truck",
            "capacity_kg": 8000,
            "capacity_m3": 30,
        },
    )
    assert veh.status_code == 201
    veh_id = veh.json()["id"]

    veh_upd = client.patch(
        f"/api/v1/vehicles/{veh_id}",
        headers=headers,
        json={"status": "dispatched"},
    )
    assert veh_upd.status_code == 200
    assert veh_upd.json()["status"] == "dispatched"
