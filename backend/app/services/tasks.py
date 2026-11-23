from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models import Department, Employee, Task, TaskComment, TaskHistory, UserAccount
from app.services.task_history import apply_changes
from app.schemas.task import (
    CommentRead, TaskAssigneeUpdate, TaskCreate, TaskEdit, TaskFilters, TaskListQuery, TaskRead,
    TaskStats, TaskStatusUpdate, beijing_today,
)
from app.services.audit import mutation
from app.services.authorization import Actor, require, visible
from app.services.exceptions import AssigneeNotFoundError, DepartmentReferenceError, TaskConflictError, TaskInputError, TaskNotFoundError


def _apply_filters(statement: Select, actor: Actor, query: TaskFilters) -> Select:
    archive_filter = Task.archived_at.is_not(None) if query.archived else Task.archived_at.is_(None)
    statement = statement.where(*visible(Task, actor), archive_filter)
    if query.keyword:
        statement = statement.where(Task.title.contains(query.keyword, autoescape=True))
    if query.due_from:
        statement = statement.where(Task.due_date >= query.due_from)
    if query.due_to:
        statement = statement.where(Task.due_date <= query.due_to)
    if query.overdue:
        statement = statement.where(Task.status != "done", Task.due_date < beijing_today())
    if query.status is not None:
        statement = statement.where(Task.status == query.status)
    if query.assignee_id is not None:
        statement = statement.where(Task.assignee_id == query.assignee_id)
    if query.unassigned:
        statement = statement.where(Task.assignee_id.is_(None))
    return statement


def list_tasks(session: Session, actor: Actor, query: TaskListQuery) -> list[TaskRead]:
    rows = session.scalars(_apply_filters(select(Task), actor, query).order_by(Task.id)
                           .offset(query.offset).limit(query.limit)).all()
    return [TaskRead.model_validate(row) for row in rows]


def get_task_stats(session: Session, actor: Actor, query: TaskFilters) -> TaskStats:
    statement = _apply_filters(select(Task.status, func.count(Task.id)), actor, query)
    counts = dict(session.execute(statement.group_by(Task.status)).all())
    return TaskStats(total=sum(counts.values()), todo=counts.get("todo", 0),
                     in_progress=counts.get("in_progress", 0), done=counts.get("done", 0))


def _find(session, actor, task_id, *, lock=False):
    query = select(Task).where(Task.id == task_id, *visible(Task, actor))
    task = session.scalar(query.with_for_update() if lock else query)
    if task is None:
        raise TaskNotFoundError("任务不存在")
    return task


def _assignee(session, actor, assignee_id):
    assignee = session.scalar(select(Employee).where(Employee.id == assignee_id, *visible(Employee, actor)))
    if assignee is None:
        raise AssigneeNotFoundError("负责人不存在")
    return assignee


def get_task(session: Session, actor: Actor, task_id: int) -> TaskRead:
    return TaskRead.model_validate(_find(session, actor, task_id))


def _require_active(task):
    if task.archived_at is not None:
        raise TaskConflictError("任务已归档，请先恢复任务")


def _update_task(session, actor, task_id, changes, *, permission, action, conflict):
    try:
        with mutation(session, actor, action, "task", task_id):
            result = update_in_transaction(session, actor, task_id, changes, permission, action)
        return result
    except IntegrityError as error:
        raise TaskConflictError(conflict) from error


def update_task_status(session: Session, actor: Actor, task_id: int, payload: TaskStatusUpdate) -> TaskRead:
    return _update_task(session, actor, task_id, payload.model_dump(), permission="tasks:status",
                        action="update_status", conflict="任务状态更新发生数据冲突，请重试")


def update_task_assignee(session: Session, actor: Actor, task_id: int, payload: TaskAssigneeUpdate) -> TaskRead:
    return _update_task(session, actor, task_id, payload.model_dump(), permission="tasks:assign",
                        action="assign", conflict="负责人更新发生数据冲突，请刷新员工选项后重试")


def edit_task(session: Session, actor: Actor, task_id: int, payload: TaskEdit) -> TaskRead:
    return _update_task(session, actor, task_id, payload.model_dump(exclude_unset=True), permission="tasks:edit",
                        action="edit", conflict="任务更新发生冲突，请刷新后重试")


def archive_task(session, actor, task_id, archived):
    with mutation(session, actor, "archive" if archived else "restore", "task", task_id):
        require(actor, "tasks:archive")
        task = _find(session, actor, task_id, lock=True)
        if (task.archived_at is not None) != archived:
            apply_changes(session, actor, task, {"archived_at": utc_now() if archived else None},
                          source="archive" if archived else "restore")
        session.flush()
        result = TaskRead.model_validate(task)
    return result


def _activity_query(actor, task_id, model):
    return (select(*model.__table__.columns, UserAccount.username)
            .join_from(model, Task, Task.id == model.task_id)
            .join(UserAccount, UserAccount.id == model.actor_id)
            .where(Task.id == task_id, *visible(Task, actor)))


def list_activity(session, actor, task_id, model, page):
    _find(session, actor, task_id)
    statement = _activity_query(actor, task_id, model).order_by(model.id.desc()).offset(page.offset).limit(page.limit)
    return session.execute(statement).mappings().all()


def list_comments(session, actor, task_id, page):
    return list_activity(session, actor, task_id, TaskComment, page)


def list_history(session, actor, task_id, page):
    return list_activity(session, actor, task_id, TaskHistory, page)


def add_comment(session, actor, task_id, payload):
    with mutation(session, actor, "comment", "task", task_id):
        task = _find(session, actor, task_id, lock=True)
        _require_active(task)
        comment = TaskComment(task_id=task.id, actor_id=actor.id, body=payload.body)
        session.add(comment)
        session.flush()
        row = session.execute(_activity_query(actor, task_id, TaskComment).where(TaskComment.id == comment.id))
        result = CommentRead.model_validate(row.mappings().one())
    return result


def _creation_department(session, actor, payload):
    department_id = payload.department_id
    if actor.role == "department_lead":
        if department_id is not None and department_id != actor.department_id:
            raise DepartmentReferenceError("所属部门不存在")
        department_id = actor.department_id
    if payload.assignee_id is not None:
        employee = _assignee(session, actor, payload.assignee_id)
        if department_id is not None and department_id != employee.department_id:
            raise AssigneeNotFoundError("负责人不在任务所属部门")
        return employee.department_id
    if department_id is not None and session.scalar(select(Department.id).where(
        Department.id == department_id, *visible(Department, actor),
    )) is None:
        raise DepartmentReferenceError("所属部门不存在")
    return department_id


def create_task(session: Session, actor: Actor, payload: TaskCreate) -> TaskRead:
    try:
        with mutation(session, actor, "create", "task") as operation:
            result = create_in_transaction(session, actor, payload)
            operation.resource_id = result.id
        return result
    except IntegrityError as error:
        raise TaskConflictError("任务创建发生数据冲突，请重新核对部门或负责人后重试") from error


def delete_task(session: Session, actor: Actor, task_id: int) -> None:
    with mutation(session, actor, "delete", "task", task_id):
        require(actor, "tasks:delete")
        task = _find(session, actor, task_id, lock=True)
        session.delete(task)
        session.flush()


def update_in_transaction(session, actor, task_id, changes, permission, action):
    require(actor, permission)
    task = _find(session, actor, task_id, lock=True)
    _require_active(task)
    if changes.get("assignee_id") is not None:
        employee = _assignee(session, actor, changes["assignee_id"])
        changes["department_id"] = employee.department_id
    due_date = changes.get("due_date")
    if due_date and due_date != task.due_date and task.status != "done" and due_date < beijing_today():
        raise TaskInputError("待办或进行中任务的新截止日期不能早于今天（北京时间）")
    apply_changes(session, actor, task, changes, source=action)
    session.flush()
    session.refresh(task)
    return TaskRead.model_validate(task)


def create_in_transaction(session, actor, payload):
    require(actor, "tasks:create")
    department_id = _creation_department(session, actor, payload)
    task = Task(organization_id=actor.organization_id, department_id=department_id,
                **payload.model_dump(exclude={"department_id"}))
    session.add(task)
    session.flush()
    return TaskRead.model_validate(task)
