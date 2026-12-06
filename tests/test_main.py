from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_crud_cycle():
    r = client.post("/items", json={"name": "Clavier", "price": 49.9})
    assert r.status_code == 201
    item_id = r.json()["id"]

    assert client.get(f"/items/{item_id}").json()["name"] == "Clavier"

    r = client.put(f"/items/{item_id}", json={"name": "Clavier RGB", "price": 59.9})
    assert r.json()["name"] == "Clavier RGB"

    assert client.delete(f"/items/{item_id}").status_code == 204
    assert client.get(f"/items/{item_id}").status_code == 404


def test_validation_error():
    r = client.post("/items", json={"name": "", "price": -1})
    assert r.status_code == 422


def test_error_endpoint():
    assert client.get("/error").status_code == 500


def test_metrics_exposed():
    client.get("/health")
    client.post("/items", json={"name": "Souris", "price": 20})
    body = client.get("/metrics").text
    assert "http_requests_total" in body
    assert "http_request_duration_seconds" in body
    assert "app_items_created_total" in body
    assert "app_items_in_store" in body
