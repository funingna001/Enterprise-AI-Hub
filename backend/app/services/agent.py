import hashlib
from datetime import timedelta
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from app.core.security import utc_now
from app.models.agent import AgentRun, AgentStep
from app.services import agent_tools, identity, tasks
from app.services.authorization import require

MAX_STEPS = 3
TIMEOUT_SECONDS = 90
ACTIVE = {"queued", "running"}


def plan(question, task_id):
    if task_id is not None:
        return ["task_detail", "knowledge_search"]
    if "统计" in question or "进度" in question:
        return ["task_stats"]
    if "待办" in question or "负责" in question:
        return ["my_tasks"]
    raise HTTPException(422, "支持查询我的待办、统计可见任务进度，或填写任务编号检索关联资料")


def reserve(session, actor, payload, settings=None):
    key = f"{payload.task_id}\0{payload.question.strip()}"
    # 保留旧规则运行的指纹，已有请求仍能幂等重试。
    if payload.planner == "agentcore":
        if payload.purpose == "create_proposal":
            require(actor, "tasks:create")
            key = "create_proposal\0" + key
        if payload.task_id is not None:
            tasks.get_task(session, actor, payload.task_id)
        key = "agentcore\0" + key
    fingerprint = hashlib.sha256(key.encode()).hexdigest()
    previous = session.scalar(select(AgentRun).where(
        AgentRun.actor_id == actor.id, AgentRun.request_id == str(payload.request_id)))
    if previous:
        if previous.fingerprint != fingerprint:
            raise HTTPException(409, "请求编号已用于其他问题")
        return previous.id, False
    if payload.planner == "agentcore":
        if not settings or not settings.rag_chat_url or not settings.rag_chat_model:
            raise HTTPException(503, "AgentCore 需要配置聊天模型地址和模型名")
        tools = []
    else:
        tools = plan(payload.question, payload.task_id)
    record = AgentRun(actor_id=actor.id, request_id=str(payload.request_id), fingerprint=fingerprint,
                      started_at=utc_now(), state="queued", task_id=payload.task_id)
    session.add(record)
    session.flush()
    for ordinal, tool in enumerate(tools):
        session.add(AgentStep(run_id=record.id, ordinal=ordinal, tool=tool, state="queued"))
    run_id = record.id
    session.commit()
    return run_id, True


def owned(session, actor, run_id, lock=False):
    query = select(AgentRun).where(AgentRun.id == run_id, AgentRun.actor_id == actor.id)
    record = session.scalar(query.with_for_update() if lock else query)
    if record is None:
        raise HTTPException(404, "执行记录不存在")
    return record


def read(session, actor, run_id):
    record = owned(session, actor, run_id, lock=True)
    if record.state in ACTIVE and utc_now() - record.started_at > timedelta(seconds=TIMEOUT_SECONDS):
        record.state, record.error = "timeout", "执行超时，请使用新编号重试"
        for step in session.scalars(select(AgentStep).where(AgentStep.run_id == run_id)):
            if step.state in ACTIVE:
                step.state = "timeout"
        session.commit()
    steps = session.scalars(select(AgentStep).where(AgentStep.run_id == run_id).order_by(AgentStep.ordinal)).all()
    # Results are revalidated against current permissions on every read.
    if record.task_id:
        tasks.get_task(session, actor, record.task_id)
    results = {}
    for step in steps:
        if step.state != "completed":
            continue
        if step.tool == "task_detail":
            results[step.id] = tasks.get_task(session, actor, record.task_id).model_dump(mode="json")
        elif step.tool in {"task_stats", "knowledge_search"} or (step.tool == "my_tasks" and actor.employee_id):
            results[step.id] = agent_tools.read_result(step.tool, step.summary or {}, session, actor, record.task_id)
    return {"id": record.id, "state": record.state, "error": record.error,
            "steps": [{"tool": step.tool, "state": step.state, "elapsed_ms": step.elapsed_ms,
                       "summary": step.summary, "result": results.get(step.id)} for step in steps]}


def cancel(session, actor, run_id):
    record = owned(session, actor, run_id, lock=True)
    if record.state in ACTIVE:
        record.state = "cancelled"
        for step in session.scalars(select(AgentStep).where(AgentStep.run_id == run_id)):
            if step.state in ACTIVE:
                step.state = "cancelled"
        session.commit()
    return {"id": run_id, "state": record.state}


def execute(factory, settings, token, run_id, question):
    started = monotonic()
    with factory() as session:
        completed = 0
        try:
            for ordinal in range(MAX_STEPS):
                session.rollback()
                session.expire_all()
                actor = identity.authenticate(session, token, lock=True)[0]
                record = owned(session, actor, run_id, lock=True)
                if record.state not in ACTIVE:
                    return
                if monotonic() - started >= TIMEOUT_SECONDS:
                    record.state, record.error = "timeout", "执行超时"
                    session.commit()
                    return
                step = session.scalar(select(AgentStep).where(
                    AgentStep.run_id == run_id, AgentStep.ordinal == ordinal))
                if step is None:
                    record.state = "completed"
                    session.commit()
                    return
                record.state, step.state = "running", "running"
                tool, step_id, task_id = step.tool, step.id, record.task_id
                session.commit()
                arguments = {"request_id": str(uuid4()), "question": question, "task_id": task_id} if task_id else {}
                actor = identity.authenticate(session, token, lock=True)[0]
                tool_started = monotonic()
                result = agent_tools.invoke(tool, arguments, session, actor, token, settings)
                session.rollback()
                session.expire_all()
                actor = identity.authenticate(session, token, lock=True)[0]
                record = owned(session, actor, run_id, lock=True)
                if record.state not in ACTIVE:
                    return
                if monotonic() - started >= TIMEOUT_SECONDS:
                    record.state, record.error = "timeout", "执行超时"
                    session.commit()
                    return
                step = session.get(AgentStep, step_id)
                step.state, step.elapsed_ms = "completed", round((monotonic() - tool_started) * 1000)
                # Persist only technical summaries. Business results are fetched under current permissions.
                step.summary = {"items": len(result)} if isinstance(result, list) else {"available": True}
                if tool == "knowledge_search":
                    step.summary = {"request_id": arguments["request_id"]}
                completed += 1
                session.commit()
            record.state, record.error = "partial", "达到执行步数限制"
            session.commit()
        except Exception:
            session.rollback()
            session.expire_all()
            record = session.get(AgentRun, run_id)
            if record and record.state in ACTIVE:
                record.state = "partial" if completed else "failed"
                record.error = "工具执行失败或访问权限已变化"
                for step in session.scalars(select(AgentStep).where(AgentStep.run_id == run_id)):
                    if step.state in ACTIVE:
                        step.state = "failed"
                session.commit()
