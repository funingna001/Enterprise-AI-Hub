from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.task import TaskCreate, TaskStatusUpdate, TaskAssigneeUpdate, EmployeeId, UtcTime


class Create(TaskCreate):
    operation: Literal["create"]


class Status(TaskStatusUpdate):
    operation: Literal["status"]
    task_id: EmployeeId


class Assign(TaskAssigneeUpdate):
    operation: Literal["assign"]
    task_id: EmployeeId


Intent = Annotated[Create | Status | Assign, Field(discriminator="operation")]


class Submit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    intent: Intent
    replaces: int | None = Field(default=None, gt=0)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    digest: str = Field(pattern="^[a-f0-9]{64}$")


class Receipt(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    state: str
    digest: str
    expires_at: UtcTime
    result_id: int | None
    preview: dict
