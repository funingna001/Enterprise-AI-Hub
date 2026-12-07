from uuid import UUID
from typing import Any, Literal
from agentcore import ToolArguments
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.task import TaskCreate


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    question: str = Field(min_length=1, max_length=1000)
    task_id: int | None = Field(default=None, gt=0, le=2147483647, strict=True,
                                description="查询关联知识时填写，仅检索本任务已关联且当前可见的资料")
    planner: Literal["rules", "agentcore"] = Field(default="rules", description="规则助手或模型选工具")
    purpose: Literal["query", "create_proposal"] = Field(default="query", description="只读查询或生成待确认的创建预览")

    @model_validator(mode="after")
    def validate_purpose(self):
        if self.purpose == "create_proposal" and (self.planner != "agentcore" or self.task_id is not None):
            raise ValueError("创建提议需要选择 AgentCore，并留空任务编号")
        return self


class CreateProposalArguments(TaskCreate, ToolArguments):
    # 沿用创建表单对 JSON 日期字符串的解析和字段校验。
    model_config = ConfigDict(strict=False, extra="forbid")


class TaskQuery(ToolArguments):
    limit: int = Field(default=20, ge=1, le=50, strict=True)


RunState = Literal["queued", "running", "completed", "failed", "partial", "timeout", "cancelled"]


class RunReceipt(BaseModel):
    id: int


class RunStatus(RunReceipt):
    state: RunState


class StepRead(BaseModel):
    tool: str
    state: RunState
    elapsed_ms: int | None
    summary: dict | None
    result: Any = None


class RunRead(RunStatus):
    error: str | None
    steps: list[StepRead]
