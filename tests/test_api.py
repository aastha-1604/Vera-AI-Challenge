
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    r = client.get("/v1/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_context_versioning():
    body = {"scope":"category","context_id":"dentists","version":1,"payload":{"slug":"dentists"}}
    assert client.post("/v1/context", json=body).status_code == 200
    assert client.post("/v1/context", json=body).status_code == 409
