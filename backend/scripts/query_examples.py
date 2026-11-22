from collections.abc import Mapping
from datetime import timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Department, Employee, Task
from app.models.identity import INITIAL_ORGANIZATION_ID


QUERY_LIMIT = 20
TASK_STATUSES = ("todo", "in_progress", "done")


def _serialize_task(row: Mapping[str, Any]) -> dict[str, Any]:
    """日期转为 ISO 字符串，MySQL 中的 UTC 时间明确使用 Z 标识。"""
    task = dict(row)
    due_date = task["due_date"]
    task["due_date"] = due_date.isoformat() if due_date is not None else None
    created_at = task["created_at"]
    # DATETIME 本身不含时区；当前模型约定数据库中的创建时间均为 UTC。
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    task["created_at"] = (
        created_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    return task


def build_query_examples(session: Session) -> dict:
    """展示固定的 ORM 查询；只读，不提交，也不刷新调用方尚未保存的数据。"""
    employee_query = (
        select(
            Employee.id,
            Employee.name,
            Employee.department_id,
            Department.name.label("department_name"),
        )
        .select_from(Employee)
        .join(Department, Employee.department_id == Department.id)
        .where(Employee.organization_id == INITIAL_ORGANIZATION_ID)
        .order_by(Employee.id)
        .limit(QUERY_LIMIT)
    )
    # 两次左连接保留未分配负责人的任务，相应员工及部门字段返回 None。
    task_scope = (Task.organization_id == INITIAL_ORGANIZATION_ID, Task.archived_at.is_(None))
    task_query = (
        select(
            Task.id,
            Task.title,
            Task.description,
            Task.assignee_id,
            Employee.name.label("assignee_name"),
            Employee.department_id.label("department_id"),
            Department.name.label("department_name"),
            Task.status,
            Task.priority,
            Task.due_date,
            Task.created_at,
        )
        .select_from(Task)
        .outerjoin(Employee, Task.assignee_id == Employee.id)
        .outerjoin(Department, Employee.department_id == Department.id)
        .where(*task_scope)
        .order_by(Task.id)
        .limit(QUERY_LIMIT)
    )
    todo_query = task_query.where(Task.status == "todo")
    # 统计全部任务，不受上面示例列表最多 20 条的限制。
    counts_query = select(Task.status, func.count(Task.id).label("count")).where(
        *task_scope
    ).group_by(
        Task.status
    )

    with session.no_autoflush:
        employee_rows = session.execute(employee_query).mappings().all()
        task_rows = session.execute(task_query).mappings().all()
        todo_rows = session.execute(todo_query).mappings().all()
        count_rows = session.execute(counts_query).mappings().all()

    counts = {row["status"]: int(row["count"]) for row in count_rows}
    return {
        "employees": [dict(row) for row in employee_rows],
        "tasks": [_serialize_task(row) for row in task_rows],
        "todo_tasks": [_serialize_task(row) for row in todo_rows],
        "status_counts": {status: counts.get(status, 0) for status in TASK_STATUSES},
    }
