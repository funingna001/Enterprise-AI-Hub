from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Employee, Task
from app.schemas.task import TaskCreate, TaskListQuery, TaskRead, TaskStatusUpdate
from app.services.exceptions import (
    AssigneeNotFoundError, TaskConflictError, TaskNotFoundError,
)


def list_tasks(session: Session, query: TaskListQuery) -> list[TaskRead]:
    statement = select(Task)
    if query.status is not None:
        statement = statement.where(Task.status == query.status)
    if query.assignee_id is not None:
        statement = statement.where(Task.assignee_id == query.assignee_id)
    rows = session.scalars(
        statement.order_by(Task.id).offset(query.offset).limit(query.limit)
    ).all()
    return [TaskRead.model_validate(row) for row in rows]


def get_task(session: Session, task_id: int) -> TaskRead:
    task = session.get(Task, task_id)
    if task is None:
        raise TaskNotFoundError("任务不存在")
    return TaskRead.model_validate(task)


def update_task_status(session: Session, task_id: int, payload: TaskStatusUpdate) -> TaskRead:
    try:
        with session.begin():
            # 锁住目标行，将查找、状态更新和响应快照放在同一事务中。
            task = session.get(Task, task_id, with_for_update=True)
            if task is None:
                raise TaskNotFoundError("任务不存在")
            task.status = payload.status
            session.flush()
            session.refresh(task)
            result = TaskRead.model_validate(task)
        # 离开事务块完成提交后才返回；包括提交阶段在内的异常会触发回滚。
        return result
    except IntegrityError as error:
        raise TaskConflictError("任务状态更新发生数据冲突，请重试") from error


def create_task(session: Session, payload: TaskCreate) -> TaskRead:
    try:
        # 查询负责人和插入共享一个事务；正常退出后才向客户端报告成功。
        with session.begin():
            if payload.assignee_id is not None:
                if session.get(Employee, payload.assignee_id) is None:
                    raise AssigneeNotFoundError("负责人不存在")
            task = Task(**payload.model_dump())
            session.add(task)
            session.flush()
            session.refresh(task)
            result = TaskRead.model_validate(task)
        return result
    except IntegrityError as error:
        # 预检查之后负责人仍可能被其他事务删除，外键是最终防线。
        raise TaskConflictError("任务创建发生数据冲突，请重新核对负责人后重试") from error
