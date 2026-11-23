from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """应用存活状态，不代表数据库或其他依赖的状态。"""

    status: Literal["ok"]
    service: Literal["enterprise-ai-hub"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]


class ReadinessError(BaseModel):
    detail: str
