from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Department, Employee, Task, UserAccount
from app.schemas.employee import EmployeeCreate, EmployeeRead, EmployeeUpdate
from app.schemas.error import Pagination
from app.services.audit import mutation
from app.services.task_history import apply_changes
from app.services.authorization import Actor, require, visible
from app.services.exceptions import DepartmentReferenceError, EmployeeConflictError, EmployeeNotFoundError


def list_employees(session: Session, actor: Actor, page: Pagination) -> list[EmployeeRead]:
    rows = session.scalars(
        select(Employee).where(*visible(Employee, actor)).order_by(Employee.id)
        .offset(page.offset).limit(page.limit)
    ).all()
    return [EmployeeRead.model_validate(row) for row in rows]


def _find(session, actor, employee_id, *, lock=False):
    query = select(Employee).where(Employee.id == employee_id, *visible(Employee, actor))
    employee = session.scalar(query.with_for_update() if lock else query)
    if employee is None:
        raise EmployeeNotFoundError("员工不存在")
    return employee


def get_employee(session: Session, actor: Actor, employee_id: int) -> EmployeeRead:
    return EmployeeRead.model_validate(_find(session, actor, employee_id))


def _check_department(session, actor, department_id):
    if session.scalar(select(Department.id).where(
        Department.organization_id == actor.organization_id, Department.id == department_id,
    )) is None:
        raise DepartmentReferenceError("所属部门不存在")


def create_employee(session: Session, actor: Actor, payload: EmployeeCreate) -> EmployeeRead:
    try:
        with mutation(session, actor, "create", "employee") as operation:
            require(actor, "directory:write")
            _check_department(session, actor, payload.department_id)
            employee = Employee(organization_id=actor.organization_id, **payload.model_dump())
            session.add(employee)
            session.flush()
            result = EmployeeRead.model_validate(employee)
            operation.resource_id = employee.id
        return result
    except IntegrityError as error:
        raise EmployeeConflictError("员工创建发生数据冲突，请重新核对所属部门后重试") from error


def _update_assigned_tasks(session, actor, employee_id, **changes):
    rows = session.scalars(select(Task).where(
        Task.organization_id == actor.organization_id, Task.assignee_id == employee_id,
    ).order_by(Task.id).with_for_update())
    for task in rows:
        apply_changes(session, actor, task, changes,
                      source="employee_delete" if "assignee_id" in changes else "employee_transfer")


def update_employee(session: Session, actor: Actor, employee_id: int, payload: EmployeeUpdate) -> EmployeeRead:
    try:
        with mutation(session, actor, "update", "employee", employee_id):
            require(actor, "directory:write")
            employee = _find(session, actor, employee_id, lock=True)
            changes = payload.model_dump(exclude_unset=True)
            if "department_id" in changes and changes["department_id"] != employee.department_id:
                _check_department(session, actor, changes["department_id"])
                _update_assigned_tasks(session, actor, employee_id, department_id=changes["department_id"])
            for field, value in changes.items():
                setattr(employee, field, value)
            session.flush()
            session.refresh(employee)
            result = EmployeeRead.model_validate(employee)
        return result
    except IntegrityError as error:
        raise EmployeeConflictError("员工修改发生数据冲突，请重新核对所属部门后重试") from error


def delete_employee(session: Session, actor: Actor, employee_id: int) -> None:
    try:
        with mutation(session, actor, "delete", "employee", employee_id):
            require(actor, "directory:write")
            employee = _find(session, actor, employee_id, lock=True)
            if session.scalar(select(UserAccount.id).where(
                UserAccount.organization_id == actor.organization_id, UserAccount.employee_id == employee_id,
            )) is not None:
                raise EmployeeConflictError("员工仍绑定账号，请先解除绑定")
            _update_assigned_tasks(session, actor, employee_id, assignee_id=None)
            session.delete(employee)
            session.flush()
    except IntegrityError as error:
        raise EmployeeConflictError("员工删除发生数据冲突，请刷新后重试") from error
