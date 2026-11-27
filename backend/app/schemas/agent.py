from uuid import UUID
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    question: str = Field(min_length=1, max_length=1000)
    task_id: int | None = Field(default=None, gt=0, le=2147483647, strict=True)


class TaskQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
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
