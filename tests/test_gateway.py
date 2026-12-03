import json

import httpx
import pytest
from fastapi.testclient import TestClient

from api_gateway.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def upstream(client, monkeypatch):
    clients = []

    def configure(service, handler):
        upstream_client = httpx.AsyncClient(
            base_url=f"http://{service}.test",
            transport=httpx.MockTransport(handler),
        )
        clients.append(upstream_client)
        monkeypatch.setattr(app.state, f"{service}_client", upstream_client)

    yield configure
    for upstream_client in clients:
        client.portal.call(upstream_client.aclose)


@pytest.mark.parametrize(
    ("method", "path", "service", "payload", "status_code"),
    [
        ("GET", "/employees?offset=2&limit=3", "employee", None, 200),
        ("POST", "/employees", "employee", {"name": "Alice"}, 201),
        ("GET", "/employees/1", "employee", None, 200),
        ("GET", "/employees/1/details", "employee", None, 200),
        ("PUT", "/employees/1", "employee", {"name": "Updated"}, 200),
        ("DELETE", "/employees/1", "employee", None, 204),
        ("GET", "/departments?offset=2&limit=3", "department", None, 200),
        ("POST", "/departments", "department", {"name": "HR"}, 201),
        ("GET", "/departments/1", "department", None, 200),
        ("PUT", "/departments/1", "department", {"name": "Updated"}, 200),
        ("DELETE", "/departments/1", "department", None, 204),
    ],
)
def test_routes_forward_method_query_body_and_response(
    client, upstream, method, path, service, payload, status_code
):
    def handler(request):
        assert request.method == method
        assert str(request.url) == f"http://{service}.test{path}"
        if payload is not None:
            assert json.loads(request.content) == payload
        if status_code == 204:
            return httpx.Response(204)
        return httpx.Response(status_code, json={"result": "forwarded"})

    upstream(service, handler)
    response = client.request(method, path, json=payload)
    assert response.status_code == status_code
    if status_code == 204:
        assert response.content == b""
    else:
        assert response.json() == {"result": "forwarded"}
        assert response.headers["content-type"] == "application/json"


@pytest.mark.parametrize("status_code", [404, 409, 422, 500, 503])
def test_backend_errors_are_preserved(client, upstream, status_code):
    upstream(
        "employee",
        lambda request: httpx.Response(status_code, json={"detail": "Backend error"}),
    )
    response = client.get("/employees/1")
    assert response.status_code == status_code
    assert response.json() == {"detail": "Backend error"}


@pytest.mark.parametrize(
    ("exception_type", "status_code"),
    [(httpx.ConnectError, 503), (httpx.ReadTimeout, 504)],
)
def test_unavailable_upstream(client, upstream, exception_type, status_code):
    def handler(request):
        raise exception_type("Test failure", request=request)

    upstream("department", handler)
    response = client.get("/departments")
    assert response.status_code == status_code
    assert "detail" in response.json()


def test_single_docs_page_and_health(client):
    schema = client.get("/openapi.json").json()
    assert "/employees" in schema["paths"]
    assert "/departments" in schema["paths"]
    assert "/employees/{employee_id}/details" in schema["paths"]
    assert client.get("/docs").status_code == 200
    assert client.get("/", follow_redirects=False).headers["location"] == "/docs"
    assert client.get("/health").json() == {"status": "ok", "service": "gateway"}
    assert client.get("/unknown").status_code == 404
    assert client.patch("/employees/1", json={}).status_code == 405
