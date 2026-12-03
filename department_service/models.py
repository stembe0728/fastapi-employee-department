from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class Department(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    name: str
    description: str = ""


class DepartmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)


class DepartmentRead(DepartmentCreate):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)

    id: int
