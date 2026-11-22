from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator, model_validator

from app.schemas.task import EmployeeId

Role = Literal["employee", "department_lead", "org_admin"]
Username = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3,
                                          max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]
LoginPassword = Annotated[SecretStr, Field(min_length=1, max_length=128)]
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    username: Username
    password: LoginPassword


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    username: Username
    password: NewPassword
    role: Role
    employee_id: EmployeeId | None = None


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role | None = None
    active: bool | None = None
    employee_id: EmployeeId | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要修改的字段")
        if any(getattr(self, key) is None for key in self.model_fields_set & {"role", "active"}):
            raise ValueError("role 和 active 不接受 null")
        return self


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    employee_id: int | None
    role: Role
    active: bool


class CurrentUser(AccountRead):
    organization_id: int
    organization_name: str
    department_id: int | None
    expires_at: AwareDatetime
    csrf_token: str
    permissions: list[str]


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    action: str
    resource: str
    resource_id: int | None
    result: str
    created_at: AwareDatetime

    @field_validator("created_at", mode="before")
    @classmethod
    def use_utc(cls, value):
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
