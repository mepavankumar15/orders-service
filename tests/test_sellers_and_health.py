"""Baseline behaviour that works correctly (TC-001 .. TC-004)."""
from tests.conftest import make_seller


def test_tc001_health_endpoint_returns_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_tc002_create_seller_returns_id_and_fields(client):
    r = client.post("/sellers", json={"name": "Acme", "email": "a@example.com"})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] > 0 and body["name"] == "Acme" and body["email"] == "a@example.com"


def test_tc003_get_unknown_seller_returns_404(client):
    assert client.get("/sellers/9999").status_code == 404


def test_tc004_create_seller_missing_field_returns_422(client):
    r = client.post("/sellers", json={"name": "NoEmail"})
    assert r.status_code == 422
