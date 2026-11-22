from datetime import date, datetime, timezone

from app.core.security import utc_now
from app.models import TaskHistory


def _display_value(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return None if value is None else str(value)


def apply_changes(session, actor, task, changes, *, source):
    """调用方持有任务行锁，字段变更与历史在同一事务内保存。"""
    for field, value in changes.items():
        previous = getattr(task, field)
        if previous == value:
            continue
        session.add(TaskHistory(task_id=task.id, actor_id=actor.id, field=field,
                                old_value=_display_value(previous), new_value=_display_value(value), source=source))
        setattr(task, field, value)
        task.updated_at = utc_now()
