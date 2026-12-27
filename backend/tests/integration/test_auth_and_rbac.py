def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "DisasterMind"


def test_register_login_refresh_and_rbac_org_isolation(client):
    # 1. Register Organization A + Admin
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA",
            "organization_slug": "mh-sdma",
            "region_code": "IN-MH",
            "email": "admin@mhsdma.gov.in",
            "full_name": "SDMA Admin",
            "password": "StrongPassword123!",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    tokens_a = reg_a.json()
    assert tokens_a["user"]["role"]["name"] == "admin"
    assert tokens_a["user"]["organization"]["slug"] == "mh-sdma"
    headers_a = {"Authorization": f"Bearer {tokens_a['access_token']}"}

    # 2. Fetch /me
    me_resp = client.get("/api/v1/auth/me", headers=headers_a)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "admin@mhsdma.gov.in"

    # 3. Create analyst user in Org A
    create_analyst = client.post(
        "/api/v1/users",
        headers=headers_a,
        json={
            "email": "analyst@mhsdma.gov.in",
            "full_name": "GIS Analyst",
            "password": "AnalystPassword123!",
            "role_name": "analyst",
        },
    )
    assert create_analyst.status_code == 201, create_analyst.text

    # 4. Login as analyst & verify RBAC blocks /users listing (admin/commander only)
    login_analyst = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@mhsdma.gov.in", "password": "AnalystPassword123!"},
    )
    assert login_analyst.status_code == 200
    analyst_headers = {"Authorization": f"Bearer {login_analyst.json()['access_token']}"}
    forbidden_resp = client.get("/api/v1/users", headers=analyst_headers)
    assert forbidden_resp.status_code == 403
    assert forbidden_resp.json()["error"]["code"] == "FORBIDDEN"

    # 5. Register Organization B & verify Org A admin only sees Org A users
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Pune Municipal NDRF",
            "organization_slug": "pune-ndrf",
            "region_code": "IN-MH-PN",
            "email": "admin@punendrf.gov.in",
            "full_name": "Pune Admin",
            "password": "StrongPassword123!",
        },
    )
    assert reg_b.status_code == 201

    org_a_users = client.get("/api/v1/users", headers=headers_a)
    assert org_a_users.status_code == 200
    emails = [u["email"] for u in org_a_users.json()["items"]]
    assert "admin@mhsdma.gov.in" in emails
    assert "analyst@mhsdma.gov.in" in emails
    assert "admin@punendrf.gov.in" not in emails

    # 6. Refresh token flow
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens_a["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["access_token"]
