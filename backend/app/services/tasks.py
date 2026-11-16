from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Employee, Task
from app.schemas.error import Pagination
from app.schemas.task import TaskCreate, TaskRead
from app.services.exceptions import (
    AssigneeNotFoundError, TaskConflictError, TaskNotFoundError,
)


def list_tasks(session: Session, page: Pagination) -> list[TaskRead]:
    rows = session.scalars(
        select(Task).order_by(Task.id).offset(page.offset).limit(page.limit)
    ).all()
    return [TaskRead.model_validate(row) for row in rows]


def get_task(session: Session, task_id: int) -> TaskRead:
    task = session.get(Task, task_id)
    if task is None:
        raise TaskNotFoundError("任务不存在")
    return TaskRead.model_validate(task)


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
