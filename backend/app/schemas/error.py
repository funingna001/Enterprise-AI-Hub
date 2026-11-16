from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    detail: str


class InputErrorResponse(BaseModel):
    """Schema 校验返回错误列表，负责人业务校验返回固定文字。"""

    detail: str | list[dict[str, Any]]


class Pagination(BaseModel):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=100)
