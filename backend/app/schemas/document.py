from typing import Literal
from pydantic import BaseModel, ConfigDict
from app.schemas.task import UtcTime

Scope = Literal["private", "department", "organization"]


class ScopeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Scope


class DocumentRead(BaseModel):
    id: int
    name: str
    organization_id: int
    owner_id: int
    department_id: int | None
    scope: Scope
    latest_number: int
    active_number: int | None
    can_manage: bool


class VersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    number: int
    filename: str
    uploader_id: int
    size: int
    checksum: str
    state: Literal["pending", "processing", "ready", "failed"]
    progress: int
    error: str | None
    created_at: UtcTime


class DocumentDetail(DocumentRead):
    versions: list[VersionRead]
