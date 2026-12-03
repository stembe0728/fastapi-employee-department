import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import Body, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

logger = logging.getLogger(__name__)

EmployeeBody = Annotated[
    dict[str, object],
    Body(
        examples=[
            {
                "name": "Alice Smith",
                "email": "alice@example.com",
                "job_title": "Software Engineer",
                "department_id": 1,
            }
        ]
    ),
]
DepartmentBody = Annotated[
    dict[str, object],
    Body(examples=[{"name": "Engineering", "description": "Builds products"}]),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with (
        httpx.AsyncClient(
            base_url=os.getenv("EMPLOYEE_SERVICE_URL", "http://127.0.0.1:8001"),
            timeout=10.0,
        ) as employee_client,
        httpx.AsyncClient(
            base_url=os.getenv("DEPARTMENT_SERVICE_URL", "http://127.0.0.1:8002"),
            timeout=10.0,
        ) as department_client,
    ):
        app.state.employee_client = employee_client
        app.state.department_client = department_client
        yield


app = FastAPI(
    title="Employee & Department API Gateway",
    description=(
        "Single entry point for both microservices. Create a department first, "
        "then create an employee using its ID. Request bodies are validated "
        "by the owning service."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


async def forward(
    request: Request,
    client: httpx.AsyncClient,
    body: dict[str, object] | None = None,
) -> Response:
    try:
        upstream = await client.request(
            request.method,
            request.url.path,
            params=request.query_params.multi_items(),
            json=body,
        )
    except httpx.TimeoutException as exc:
        logger.warning("Upstream timed out for %s: %s", request.url.path, exc)
        raise HTTPException(status_code=504, detail="Upstream service timed out") from exc
    except httpx.RequestError as exc:
        logger.warning("Upstream unavailable for %s: %s", request.url.path, exc)
        raise HTTPException(
            status_code=503, detail="Upstream service is unavailable"
        ) from exc
    # httpx decodes content, so do not forward transfer or encoding headers.
    headers = {}
    if "content-type" in upstream.headers:
        headers["content-type"] = upstream.headers["content-type"]
    return Response(
        content=upstream.content, status_code=upstream.status_code, headers=headers
    )


@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse("/docs")


@app.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "gateway"}


@app.get("/departments", tags=["Departments"])
async def list_departments(request: Request, offset: int = 0, limit: int = 100):
    return await forward(request, request.app.state.department_client)


@app.post("/departments", status_code=201, tags=["Departments"])
async def create_department(request: Request, body: DepartmentBody):
    return await forward(request, request.app.state.department_client, body)


@app.get("/departments/{department_id}", tags=["Departments"])
async def get_department(department_id: int, request: Request):
    return await forward(request, request.app.state.department_client)


@app.put("/departments/{department_id}", tags=["Departments"])
async def update_department(
    department_id: int, request: Request, body: DepartmentBody
):
    return await forward(request, request.app.state.department_client, body)


@app.delete("/departments/{department_id}", status_code=204, tags=["Departments"])
async def delete_department(department_id: int, request: Request):
    return await forward(request, request.app.state.department_client)


@app.get("/employees", tags=["Employees"])
async def list_employees(request: Request, offset: int = 0, limit: int = 100):
    return await forward(request, request.app.state.employee_client)


@app.post("/employees", status_code=201, tags=["Employees"])
async def create_employee(request: Request, body: EmployeeBody):
    return await forward(request, request.app.state.employee_client, body)


@app.get("/employees/{employee_id}", tags=["Employees"])
async def get_employee(employee_id: int, request: Request):
    return await forward(request, request.app.state.employee_client)


@app.get("/employees/{employee_id}/details", tags=["Employees"])
async def get_employee_details(employee_id: int, request: Request):
    return await forward(request, request.app.state.employee_client)


@app.put("/employees/{employee_id}", tags=["Employees"])
async def update_employee(employee_id: int, request: Request, body: EmployeeBody):
    return await forward(request, request.app.state.employee_client, body)


@app.delete("/employees/{employee_id}", status_code=204, tags=["Employees"])
async def delete_employee(employee_id: int, request: Request):
    return await forward(request, request.app.state.employee_client)
