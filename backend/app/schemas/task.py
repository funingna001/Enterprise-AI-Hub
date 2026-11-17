from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.error import Pagination


TaskStatus = Literal["todo", "in_progress", "done"]
TaskPriority = Literal["low", "medium", "high"]
EmployeeId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]


class TaskListQuery(Pagination):
    status: TaskStatus | None = None
    # URL 查询参数是字符串，需要解析为整数；请求体的 EmployeeId 则严格要求整数。
    assignee_id: int | None = Field(default=None, gt=0, le=2147483647)


class TaskStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus = Field(examples=["in_progress"])


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200, examples=["整理业务需求"])
    description: str | None = None
    assignee_id: EmployeeId | None = None
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    due_date: date | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("description")
    @classmethod
    def check_description_capacity(cls, value: str | None) -> str | None:
        # MySQL TEXT 按字节限制容量；中文和 emoji 可能占多个字节。
        if value is not None and len(value.encode("utf-8")) > 65535:
            raise ValueError("描述的 UTF-8 编码不能超过 65535 字节")
        return value


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    assignee_id: int | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def use_utc(cls, value: datetime) -> datetime:
        # 现有 DATETIME(6) 保存 UTC，但驱动读取时不附带时区。
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
