from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class Employee(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    name: str
    email: str
    job_title: str
    department_id: int = SQLField(index=True)


class EmployeeCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=254)
    job_title: str = Field(min_length=1, max_length=100)
    department_id: int = Field(gt=0)


class EmployeeRead(EmployeeCreate):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)

    id: int


class DepartmentInfo(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(max_length=500)


class EmployeeDetail(EmployeeRead):
    department: DepartmentInfo
