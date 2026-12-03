import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from sqlmodel import Session, select

from .database import create_db_and_tables, get_session
from .models import (
    DepartmentInfo,
    Employee,
    EmployeeCreate,
    EmployeeDetail,
    EmployeeRead,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with httpx.Client(
        base_url=os.getenv("DEPARTMENT_SERVICE_URL", "http://127.0.0.1:8002"),
        timeout=5.0,
    ) as client:
        app.state.department_client = client
        yield


app = FastAPI(
    title="Employee Service",
    description="Owns employees. Uses httpx to retrieve and validate departments.",
    version="1.0.0",
    lifespan=lifespan,
)
SessionDep = Annotated[Session, Depends(get_session)]


def get_department_client(request: Request) -> httpx.Client:
    return request.app.state.department_client


DepartmentClientDep = Annotated[httpx.Client, Depends(get_department_client)]


def fetch_department(
    department_id: int, client: httpx.Client, *, missing_status: int = 422
) -> DepartmentInfo:
    try:
        response = client.get(f"/departments/{department_id}")
    except httpx.RequestError as exc:
        logger.warning("Department service request failed: %s", exc)
        raise HTTPException(
            status_code=503, detail="Department service is unavailable"
        ) from exc

    if response.status_code == 404:
        raise HTTPException(
            status_code=missing_status,
            detail=f"Department {department_id} does not exist",
        )
    if response.status_code != 200:
        logger.warning("Department service returned HTTP %s", response.status_code)
        raise HTTPException(
            status_code=503, detail="Department service returned an unexpected response"
        )
    try:
        department = DepartmentInfo.model_validate(response.json())
    except ValueError as exc:
        logger.warning("Department service returned invalid data: %s", exc)
        raise HTTPException(
            status_code=503, detail="Department service returned invalid data"
        ) from exc
    if department.id != department_id:
        logger.warning("Department service returned a mismatched department ID")
        raise HTTPException(
            status_code=503, detail="Department service returned an unexpected department"
        )
    return department


def find_employee(employee_id: int, session: Session) -> Employee:
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    return employee


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "employee"}


@app.post(
    "/employees",
    response_model=EmployeeRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Employees"],
)
def create_employee(
    data: EmployeeCreate, session: SessionDep, department_client: DepartmentClientDep
):
    fetch_department(data.department_id, department_client)
    employee = Employee(**data.model_dump())
    session.add(employee)
    session.commit()
    session.refresh(employee)
    return employee


@app.get("/employees", response_model=list[EmployeeRead], tags=["Employees"])
def list_employees(
    session: SessionDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
):
    return session.exec(
        select(Employee).order_by(Employee.id).offset(offset).limit(limit)
    ).all()


@app.get(
    "/employees/{employee_id}",
    response_model=EmployeeRead,
    tags=["Employees"],
)
def get_employee(employee_id: int, session: SessionDep):
    return find_employee(employee_id, session)


@app.get(
    "/employees/{employee_id}/details",
    response_model=EmployeeDetail,
    tags=["Employees"],
)
def get_employee_details(
    employee_id: int, session: SessionDep, department_client: DepartmentClientDep
):
    employee = find_employee(employee_id, session)
    department = fetch_department(
        employee.department_id, department_client, missing_status=409
    )
    return EmployeeDetail(
        **EmployeeRead.model_validate(employee).model_dump(),
        department=department,
    )


@app.put(
    "/employees/{employee_id}",
    response_model=EmployeeRead,
    tags=["Employees"],
)
def update_employee(
    employee_id: int,
    data: EmployeeCreate,
    session: SessionDep,
    department_client: DepartmentClientDep,
):
    employee = find_employee(employee_id, session)
    fetch_department(data.department_id, department_client)
    employee.sqlmodel_update(data.model_dump())
    session.add(employee)
    session.commit()
    session.refresh(employee)
    return employee


@app.delete(
    "/employees/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Employees"],
)
def delete_employee(employee_id: int, session: SessionDep):
    employee = find_employee(employee_id, session)
    session.delete(employee)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
