import pytest
from fastapi.testclient import TestClient

from department_service import database
from department_service.main import app


@pytest.fixture
def client(temporary_engine, monkeypatch):
    monkeypatch.setattr(database, "engine", temporary_engine)
    with TestClient(app) as test_client:
        yield test_client


def test_department_crud_and_persistence(client):
    created = client.post(
        "/departments", json={"name": "Engineering", "description": "Builds products"}
    )
    assert created.status_code == 201
    department_id = created.json()["id"]
    assert client.get(f"/departments/{department_id}").json() == created.json()
    assert client.get("/departments").json() == [created.json()]

    updated = client.put(
        f"/departments/{department_id}",
        json={"name": "Platform", "description": "Internal tools"},
    )
    assert updated.status_code == 200
    assert client.get(f"/departments/{department_id}").json()["name"] == "Platform"
    assert client.delete(f"/departments/{department_id}").status_code == 204
    assert client.get(f"/departments/{department_id}").status_code == 404
    assert client.get("/departments").json() == []


def test_missing_department(client):
    assert client.get("/departments/999").status_code == 404
    assert client.put("/departments/999", json={"name": "HR"}).status_code == 404
    assert client.delete("/departments/999").status_code == 404


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_invalid_department_name(client, name):
    assert client.post("/departments", json={"name": name}).status_code == 422


def test_pagination_and_health(client):
    for name in ["Engineering", "HR"]:
        assert client.post("/departments", json={"name": name}).status_code == 201
    assert len(client.get("/departments?offset=1&limit=1").json()) == 1
    assert client.get("/departments?limit=0").status_code == 422
    assert client.get("/departments?offset=-1").status_code == 422
    assert client.get("/health").json() == {"status": "ok", "service": "department"}
