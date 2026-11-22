from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DepartmentId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]


class EmployeeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100, examples=["张三"])
    department_id: DepartmentId

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class EmployeeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 默认值仅用于允许省略；非空类型拒绝请求中显式提供 null。
    # service 必须用 exclude_unset=True，不能把省略字段的默认值写入数据库。
    name: str = Field(default=None, min_length=1, max_length=100, description="省略时保持原值；不接受 null")
    department_id: DepartmentId = Field(default=None, description="省略时保持原值；不接受 null")

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要修改的字段")
        return self


class EmployeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    department_id: int
