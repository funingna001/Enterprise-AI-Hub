from dataclasses import dataclass

from app.models import Department, Employee, Task
from app.schemas.identity import Role
from app.services.exceptions import PermissionDeniedError

PERMISSIONS: dict[Role, tuple[str, ...]] = {
    "employee": ("tasks:status",),
    "department_lead": ("tasks:status", "tasks:create", "tasks:assign", "tasks:edit", "tasks:archive"),
    "org_admin": (
        "tasks:status", "tasks:create", "tasks:assign", "tasks:edit", "tasks:archive", "tasks:delete",
        "directory:write", "accounts:manage", "audit:read",
    ),
}


@dataclass(frozen=True)
class Actor:
    id: int
    organization_id: int
    role: Role
    employee_id: int | None = None
    department_id: int | None = None

    @property
    def permissions(self) -> tuple[str, ...]:
        return PERMISSIONS[self.role]


def require(actor: Actor, permission: str) -> None:
    if permission not in actor.permissions:
        raise PermissionDeniedError("当前账号没有此操作权限")


def visible(model, actor: Actor):
    """用于列表、详情和更新的同一组织/角色条件。"""
    conditions = [model.organization_id == actor.organization_id]
    if actor.role == "org_admin":
        return conditions
    if model is Department:
        conditions.append(Department.id == actor.department_id)
    elif model is Employee:
        conditions.append(
            Employee.id == actor.employee_id if actor.role == "employee"
            else Employee.department_id == actor.department_id
        )
    elif model is Task:
        conditions.append(
            Task.assignee_id == actor.employee_id if actor.role == "employee"
            else Task.department_id == actor.department_id
        )
    return conditions
