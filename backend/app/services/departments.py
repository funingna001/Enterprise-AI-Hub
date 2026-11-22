from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Department, Employee, Task
from app.schemas.department import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.schemas.error import Pagination
from app.services.audit import mutation
from app.services.authorization import Actor, require, visible
from app.services.exceptions import DepartmentConflictError, DepartmentNotFoundError


def list_departments(session: Session, actor: Actor, page: Pagination) -> list[DepartmentRead]:
    rows = session.scalars(
        select(Department).where(*visible(Department, actor)).order_by(Department.id)
        .offset(page.offset).limit(page.limit)
    ).all()
    return [DepartmentRead.model_validate(row) for row in rows]


def _find(session, actor, department_id, *, lock=False):
    query = select(Department).where(Department.id == department_id, *visible(Department, actor))
    department = session.scalar(query.with_for_update() if lock else query)
    if department is None:
        raise DepartmentNotFoundError("部门不存在")
    return department


def get_department(session: Session, actor: Actor, department_id: int) -> DepartmentRead:
    return DepartmentRead.model_validate(_find(session, actor, department_id))


def _check_name(session, actor, name, exclude_id=None):
    query = select(Department.id).where(Department.organization_id == actor.organization_id, Department.name == name)
    if exclude_id is not None:
        query = query.where(Department.id != exclude_id)
    if session.scalar(query) is not None:
        raise DepartmentConflictError("部门名称已存在")


def create_department(session: Session, actor: Actor, payload: DepartmentCreate) -> DepartmentRead:
    try:
        with mutation(session, actor, "create", "department") as operation:
            require(actor, "directory:write")
            _check_name(session, actor, payload.name)
            department = Department(name=payload.name, organization_id=actor.organization_id)
            session.add(department)
            session.flush()
            result = DepartmentRead.model_validate(department)
            operation.resource_id = department.id
        return result
    except IntegrityError as error:
        raise DepartmentConflictError("部门名称已存在或数据发生冲突，请刷新后重试") from error


def update_department(session: Session, actor: Actor, department_id: int, payload: DepartmentUpdate) -> DepartmentRead:
    try:
        with mutation(session, actor, "update", "department", department_id):
            require(actor, "directory:write")
            department = _find(session, actor, department_id, lock=True)
            _check_name(session, actor, payload.name, department_id)
            department.name = payload.name
            session.flush()
            session.refresh(department)
            result = DepartmentRead.model_validate(department)
        return result
    except IntegrityError as error:
        raise DepartmentConflictError("部门名称已存在或数据发生冲突，请刷新后重试") from error


def delete_department(session: Session, actor: Actor, department_id: int) -> None:
    try:
        with mutation(session, actor, "delete", "department", department_id):
            require(actor, "directory:write")
            department = _find(session, actor, department_id, lock=True)
            for model in (Employee, Task):
                referenced = session.scalar(select(model.id).where(
                    model.organization_id == actor.organization_id, model.department_id == department_id,
                ).limit(1))
                if referenced is not None:
                    raise DepartmentConflictError("部门仍有员工或任务，不能删除")
            session.delete(department)
            session.flush()
    except IntegrityError as error:
        raise DepartmentConflictError("部门仍被引用或数据发生冲突，请刷新后重试") from error
