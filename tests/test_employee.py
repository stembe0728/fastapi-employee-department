import httpx
import pytest
from fastapi.testclient import TestClient

from employee_service import database
from employee_service.main import app, get_department_client

EMPLOYEE = {
    "name": "Alice Smith",
    "email": "alice@example.com",
    "job_title": "Software Engineer",
    "department_id": 1,
}
DEPARTMENT = {"id": 1, "name": "Engineering", "description": "Builds products"}


@pytest.fixture
def client(temporary_engine, monkeypatch):
    monkeypatch.setattr(database, "engine", temporary_engine)

    def handler(request):
        assert request.url.path == "/departments/1"
        return httpx.Response(200, json=DEPARTMENT)

    with httpx.Client(
        base_url="http://department.test", transport=httpx.MockTransport(handler)
    ) as department_client:
        app.dependency_overrides[get_department_client] = lambda: department_client
        try:
            with TestClient(app) as test_client:
                yield test_client
        finally:
            app.dependency_overrides.clear()


def test_employee_crud_and_details(client):
    created = client.post("/employees", json=EMPLOYEE)
    assert created.status_code == 201
    employee_id = created.json()["id"]
    assert client.get(f"/employees/{employee_id}").json() == created.json()
    assert client.get("/employees").json() == [created.json()]

    details = client.get(f"/employees/{employee_id}/details")
    assert details.status_code == 200
    assert details.json() == {**created.json(), "department": DEPARTMENT}

    updated = client.put(
        f"/employees/{employee_id}", json={**EMPLOYEE, "job_title": "Team Lead"}
    )
    assert updated.status_code == 200
    assert client.get(f"/employees/{employee_id}").json()["job_title"] == "Team Lead"
    assert client.delete(f"/employees/{employee_id}").status_code == 204
    assert client.get(f"/employees/{employee_id}").status_code == 404
    assert client.get("/employees").json() == []


@pytest.mark.parametrize(
    "change",
    [
        {"name": "   "},
        {"email": "not-an-email"},
        {"job_title": ""},
        {"department_id": 0},
    ],
)
def test_invalid_employee(client, change):
    assert client.post("/employees", json={**EMPLOYEE, **change}).status_code == 422
    assert client.get("/employees").json() == []


def test_missing_employee(client):
    assert client.get("/employees/999").status_code == 404
    assert client.get("/employees/999/details").status_code == 404
    assert client.put("/employees/999", json=EMPLOYEE).status_code == 404
    assert client.delete("/employees/999").status_code == 404


def test_pagination_and_health(client):
    assert client.get("/employees?offset=-1").status_code == 422
    assert client.get("/employees?limit=101").status_code == 422
    assert client.get("/health").json() == {"status": "ok", "service": "employee"}


@pytest.mark.parametrize(
    ("failure", "expected_status"),
    [
        ("not_found", 422),
        ("timeout", 503),
        ("server_error", 503),
        ("invalid_json", 503),
        ("invalid_schema", 503),
        ("wrong_department", 503),
    ],
)
def test_department_failure_does_not_save_employee(client, failure, expected_status):
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("Department timed out", request=request)
        if failure == "not_found":
            return httpx.Response(404)
        if failure == "server_error":
            return httpx.Response(500)
        if failure == "invalid_json":
            return httpx.Response(200, text="not json")
        if failure == "invalid_schema":
            return httpx.Response(200, json={"name": "Missing ID"})
        return httpx.Response(200, json={**DEPARTMENT, "id": 2})

    with httpx.Client(
        base_url="http://department.test", transport=httpx.MockTransport(handler)
    ) as department_client:
        app.dependency_overrides[get_department_client] = lambda: department_client
        response = client.post("/employees", json=EMPLOYEE)
    assert response.status_code == expected_status
    assert "detail" in response.json()
    assert client.get("/employees").json() == []


def test_deleted_department_and_failed_update_preserve_employee(client):
    created = client.post("/employees", json=EMPLOYEE).json()
    employee_id = created["id"]
    with httpx.Client(
        base_url="http://department.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(404)),
    ) as department_client:
        app.dependency_overrides[get_department_client] = lambda: department_client
        assert client.get(f"/employees/{employee_id}/details").status_code == 409
        updated = client.put(
            f"/employees/{employee_id}", json={**EMPLOYEE, "job_title": "Changed"}
        )
        assert updated.status_code == 422
    assert client.get(f"/employees/{employee_id}").json() == created
