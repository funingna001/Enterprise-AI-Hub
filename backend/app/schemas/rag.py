from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    question: str = Field(min_length=1, max_length=1000)
    task_id: int | None = Field(default=None, gt=0, le=2147483647)


class Source(BaseModel):
    chunk_id: int
    document_id: int
    name: str
    version: int
    ordinal: int
    section: str
    line_start: int
    line_end: int
    text: str


class Answer(BaseModel):
    status: Literal["answered", "insufficient"]
    answer: str
    citations: list[Source]
