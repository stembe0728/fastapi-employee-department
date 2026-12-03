from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from sqlmodel import Session, select

from .database import create_db_and_tables, get_session
from .models import Department, DepartmentCreate, DepartmentRead


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(
    title="Department Service",
    description="Owns department data and its own SQLite database.",
    version="1.0.0",
    lifespan=lifespan,
)
SessionDep = Annotated[Session, Depends(get_session)]


def find_department(department_id: int, session: Session) -> Department:
    department = session.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")
    return department


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "department"}


@app.post(
    "/departments",
    response_model=DepartmentRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Departments"],
)
def create_department(data: DepartmentCreate, session: SessionDep):
    department = Department(**data.model_dump())
    session.add(department)
    session.commit()
    session.refresh(department)
    return department


@app.get("/departments", response_model=list[DepartmentRead], tags=["Departments"])
def list_departments(
    session: SessionDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
):
    return session.exec(
        select(Department).order_by(Department.id).offset(offset).limit(limit)
    ).all()


@app.get(
    "/departments/{department_id}",
    response_model=DepartmentRead,
    tags=["Departments"],
)
def get_department(department_id: int, session: SessionDep):
    return find_department(department_id, session)


@app.put(
    "/departments/{department_id}",
    response_model=DepartmentRead,
    tags=["Departments"],
)
def update_department(
    department_id: int, data: DepartmentCreate, session: SessionDep
):
    department = find_department(department_id, session)
    department.sqlmodel_update(data.model_dump())
    session.add(department)
    session.commit()
    session.refresh(department)
    return department


@app.delete(
    "/departments/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Departments"],
)
def delete_department(department_id: int, session: SessionDep):
    department = find_department(department_id, session)
    session.delete(department)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
