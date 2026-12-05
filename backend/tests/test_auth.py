"""认证全流程集成测试（SQLite + TestClient，不 mock DB）。"""


def test_health_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200


def test_unauthenticated_blocked(client):
    r = client.get("/api/documents")
    assert r.status_code == 401


def test_login_sets_cookie(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    assert r.status_code == 200
    assert "access_token" in r.cookies


def test_wrong_password(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert r.status_code == 401


def test_me_after_login(client):
    client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["username"] == "admin"
    assert r.json()["role"] == "admin"


def test_refresh_after_login(client):
    client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    r = client.post("/api/auth/refresh")
    assert r.status_code == 200


def test_logout_clears_access(client):
    client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    r = client.post("/api/auth/logout")
    assert r.status_code == 200
    # 登出后再访问应 401
    r2 = client.get("/api/documents")
    assert r2.status_code == 401


def test_request_id_header(client):
    r = client.get("/api/health")
    assert r.headers.get("x-request-id") is not None


def test_request_id_passthrough(client):
    r = client.get("/api/health", headers={"X-Request-ID": "trace-abc"})
    assert r.headers.get("x-request-id") == "trace-abc"
