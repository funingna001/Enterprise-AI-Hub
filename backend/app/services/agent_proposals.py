import hashlib
import json
from datetime import timedelta

from fastapi import HTTPException
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import utc_now
from app.models import TaskHistory
from app.models.proposal import Proposal, ProposalEvent
from app.schemas.agent_proposal import Intent, Create, Assign
from app.schemas.task import TaskCreate
from app.services import tasks
from app.services.audit import add_audit
from app.services.authorization import require
from app.services.exceptions import (PermissionDeniedError, TaskNotFoundError, TaskConflictError,
                                     DepartmentReferenceError, AssigneeNotFoundError, TaskInputError)

BUSINESS_ERRORS = (PermissionDeniedError, TaskNotFoundError, TaskConflictError,
                   DepartmentReferenceError, AssigneeNotFoundError, TaskInputError, ValidationError)


def owned(session, actor, proposal_id):
    row = session.scalar(select(Proposal).where(Proposal.actor_id == actor.id,
        Proposal.organization_id == actor.organization_id, Proposal.id == proposal_id).with_for_update())
    if row is None:
        raise HTTPException(404, "提议不存在")
    return row


def transition(session, row, state):
    row.state = state
    session.add(ProposalEvent(proposal_id=row.id, state=state, occurred_at=utc_now()))


def preview(session, actor, intent):
    values = intent.model_dump(mode="json", exclude={"operation", "task_id"})
    if isinstance(intent, Create):
        require(actor, "tasks:create")
        department = tasks._creation_department(session, actor, intent)
        return {"operation": "create", "current": None, "target": {**values, "department_id": department},
                "impact": "创建一条任务，并更新可见任务统计"}
    require(actor, "tasks:assign" if isinstance(intent, Assign) else "tasks:status")
    task = tasks._find(session, actor, intent.task_id, lock=True)
    tasks._require_active(task)
    if isinstance(intent, Assign):
        target_department = task.department_id
        if intent.assignee_id is not None:
            target_department = tasks._assignee(session, actor, intent.assignee_id).department_id
        values["department_id"] = target_department
    return {"operation": intent.operation, "task_id": task.id, "title": task.title,
            "version": task.updated_at.isoformat() if task.updated_at else None,
            "current": {key: getattr(task, key) for key in values}, "target": values,
            "impact": "重新计算任务可见范围及负责人统计" if isinstance(intent, Assign) else "更新任务状态统计"}


def fingerprint(row):
    data = [row.actor_id, row.organization_id, row.request_id, row.intent, row.preview, row.expires_at.isoformat()]
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def submit(session, actor, payload):
    row = submit_in_transaction(session, actor, payload)
    session.commit()
    return row


def submit_in_transaction(session, actor, payload):
    intent = payload.intent.model_dump(mode="json")
    row = session.scalar(select(Proposal).where(Proposal.actor_id == actor.id,
        Proposal.organization_id == actor.organization_id, Proposal.request_id == str(payload.request_id)))
    if row:
        if row.intent != intent:
            raise HTTPException(409, "请求编号已用于不同参数")
        return row
    snapshot = preview(session, actor, payload.intent)
    if payload.replaces:
        old = owned(session, actor, payload.replaces)
        if old.state in ("pending", "confirmed"):
            transition(session, old, "superseded")
        elif old.state == "executed":
            raise HTTPException(409, "原提议已执行，请重新查看任务")
    row = Proposal(actor_id=actor.id, organization_id=actor.organization_id, request_id=str(payload.request_id),
                   intent=intent, preview=snapshot, expires_at=utc_now() + timedelta(minutes=5), state="pending")
    row.digest = fingerprint(row)
    session.add(row)
    session.flush()
    transition(session, row, "pending")
    return row


def expire(session, row):
    if row.state in ("pending", "confirmed") and row.expires_at <= utc_now():
        transition(session, row, "expired")
        session.commit()
    return row


def write_task(session, actor, intent):
    if isinstance(intent, Create):
        result = tasks.create_in_transaction(session, actor, TaskCreate.model_validate(
            intent.model_dump(exclude={"operation"})))
        session.add(TaskHistory(task_id=result.id, actor_id=actor.id, field="title", old_value=None,
                                new_value=result.title, source="agent_create"))
    else:
        permission = "tasks:assign" if isinstance(intent, Assign) else "tasks:status"
        result = tasks.update_in_transaction(session, actor, intent.task_id,
            intent.model_dump(exclude={"operation", "task_id"}), permission, "agent_" + intent.operation)
    add_audit(session, actor, "agent_" + intent.operation, "task", result.id, "success")
    return result.id


def decide(session, actor, proposal_id, action, digest):
    row = expire(session, owned(session, actor, proposal_id))
    if row.digest != digest or fingerprint(row) != row.digest:
        raise HTTPException(409, "提议内容已变化，请重新预览")
    if action == "execute" and row.state == "executed":
        return row
    targets = {"confirm": "confirmed", "reject": "rejected", "cancel": "cancelled"}
    if action in targets and row.state == targets[action]:
        return row
    allowed = {"confirm": {"pending"}, "reject": {"pending"}, "cancel": {"pending", "confirmed"},
               "execute": {"confirmed"}}
    if row.state not in allowed[action]:
        raise HTTPException(409, f"当前提议状态为 {row.state}，无法执行此操作")
    if action == "execute":
        try:
            with session.begin_nested():
                intent = TypeAdapter(Intent).validate_python(row.intent)
                if preview(session, actor, intent) != row.preview:
                    raise TaskConflictError("任务或负责人数据已变化")
                transition(session, row, "executing")
                row.result_id = write_task(session, actor, intent)
                transition(session, row, "executed")
                session.flush()
        except BUSINESS_ERRORS as exc:
            transition(session, row, "invalidated")
            session.commit()
            raise HTTPException(409, "权限、数据或有效参数已变化，请重新生成提议") from exc
        except SQLAlchemyError:
            # A failure before commit rolls back the savepoint and all task changes.
            transition(session, row, "failed")
            session.commit()
            raise HTTPException(503, "写入未完成，请查询提议状态后重新预览") from None
    else:
        transition(session, row, targets[action])
    session.commit()
    return row
