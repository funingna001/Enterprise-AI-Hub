from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, ValidationInfo, field_validator, model_validator

from app.schemas.employee import DepartmentId
from app.schemas.error import Pagination


TaskStatus = Literal["todo", "in_progress", "done"]
TaskPriority = Literal["low", "medium", "high"]
EmployeeId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
BEIJING_TIME = timezone(timedelta(hours=8))


def beijing_today() -> date:
    return datetime.now(BEIJING_TIME).date()


def strip_string(value):
    return value.strip() if isinstance(value, str) else value


def check_description(value: str) -> str:
    if len(value.encode("utf-8")) > 65535:
        raise ValueError("描述的 UTF-8 编码不能超过 65535 字节")
    return value


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


UtcTime = Annotated[datetime, AfterValidator(as_utc)]
Title = Annotated[str, Field(min_length=1, max_length=200), BeforeValidator(strip_string)]
Description = Annotated[str, AfterValidator(check_description)]


class TaskFilters(BaseModel):
    keyword: Title | None = Field(default=None, description="按标题查找字面子串")
    due_from: date | None = Field(default=None, description="截止日期下限，含当天")
    due_to: date | None = Field(default=None, description="截止日期上限，含当天")
    overdue: bool = Field(default=False, description="true 仅查截止日早于北京今天且未完成的任务")
    archived: bool = Field(default=False, description="false 查未归档，true 查已归档")
    status: TaskStatus | None = None
    # URL 查询参数是字符串，需要解析为整数；请求体的 EmployeeId 则严格要求整数。
    assignee_id: int | None = Field(default=None, gt=0, le=2147483647)
    unassigned: bool = False

    @model_validator(mode="after")
    def check_assignee_filter(self):
        if self.due_from and self.due_to and self.due_from > self.due_to:
            raise ValueError("开始日期不能晚于结束日期")
        if self.unassigned and self.assignee_id is not None:
            raise ValueError("未分配筛选不能同时指定负责人")
        return self


class TaskListQuery(TaskFilters, Pagination):
    pass


class TaskStats(BaseModel):
    total: int = Field(ge=0, description="当前筛选下全部任务数，不受分页影响")
    todo: int = Field(ge=0)
    in_progress: int = Field(ge=0)
    done: int = Field(ge=0)


class TaskStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus = Field(examples=["in_progress"])


class TaskAssigneeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignee_id: EmployeeId | None = Field(description="必须提供；整数表示分配员工，null 表示取消分配")


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title = Field(examples=["整理业务需求"])
    description: Description | None = None
    assignee_id: EmployeeId | None = None
    department_id: DepartmentId | None = Field(default=None, description="任务所属部门；省略时由角色或负责人推导")
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    due_date: date | None = Field(default=None, description="按北京时间判断，只有已完成任务可填写过去的截止日期")

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, value: date | None, info: ValidationInfo) -> date | None:
        if (value is not None and info.data.get("status") in ("todo", "in_progress")
                and value < beijing_today()):
            raise ValueError("待办或进行中任务的截止日期不能早于今天（北京时间）")
        return value


class TaskEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title = Field(default=None, description="可省略，不可清空")
    description: Description | None = None
    priority: TaskPriority = Field(default=None, description="可省略，不可清空")
    due_date: date | None = None
    assignee_id: EmployeeId | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要修改的字段")
        return self


class TaskArchive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    archived: StrictBool


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: Annotated[str, Field(min_length=1, max_length=2000), BeforeValidator(strip_string)]


class ActivityRead(BaseModel):
    id: int
    actor_id: int
    username: str
    created_at: UtcTime


class CommentRead(ActivityRead):
    body: str


class HistoryRead(ActivityRead):
    field: str
    old_value: str | None
    new_value: str | None
    source: str


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    assignee_id: int | None
    department_id: int | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    created_at: UtcTime
    updated_at: UtcTime | None = None
    archived_at: UtcTime | None = None
