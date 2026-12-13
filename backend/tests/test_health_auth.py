from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    client = TestClient(app)
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_servicenow_mapping_is_mock():
    client = TestClient(app)
    resp = client.get("/api/v1/servicenow/mapping")
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "mock"
    assert data["connected"] is False
