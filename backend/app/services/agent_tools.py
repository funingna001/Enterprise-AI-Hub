from fastapi import HTTPException
from sqlalchemy import select
from app.models import RagRequest
from app.schemas.agent import TaskQuery
from app.schemas.task import TaskFilters, TaskListQuery
from app.schemas.rag import Question
from app.services import tasks, rag
from app.services.rag_retrieval import materialize


def my_tasks(session, actor, query: TaskQuery):
    if actor.employee_id is None:
        raise HTTPException(422, "当前账号尚未绑定员工")
    return [item.model_dump(mode="json") for item in tasks.list_tasks(
        session, actor, TaskListQuery(assignee_id=actor.employee_id, status="todo", limit=query.limit))]


def task_stats(session, actor):
    return tasks.get_task_stats(session, actor, TaskFilters()).model_dump(mode="json")


def read_result(name, summary, session, actor, task_id):
    if name == "my_tasks":
        return my_tasks(session, actor, TaskQuery.model_validate(summary.get("arguments", {})))
    if name == "task_stats":
        return task_stats(session, actor)
    if name != "knowledge_search":
        raise HTTPException(422, "工具不可用")
    # 重读原始引用坐标，避免重新检索时把另一份文档误当作当初的依据。
    receipt = session.scalar(select(RagRequest).where(RagRequest.actor_id == actor.id,
        RagRequest.request_id == summary.get("request_id"), RagRequest.state == "done"))
    if receipt is None or task_id is None:
        raise HTTPException(409, "知识查询记录已失效，请重新提问")
    return materialize(session, actor, task_id, receipt.spans).model_dump(mode="json")


def invoke(name, arguments, session, actor, token, settings):
    if name == "my_tasks":
        return my_tasks(session, actor, TaskQuery.model_validate(arguments))
    if name == "task_stats":
        TaskQuery.model_validate(arguments)
        return task_stats(session, actor)
    if name == "task_detail":
        payload = Question.model_validate(arguments)
        if payload.task_id is None:
            raise HTTPException(422, "请提供任务编号")
        return tasks.get_task(session, actor, payload.task_id).model_dump(mode="json")
    if name == "knowledge_search":
        payload = Question.model_validate(arguments)
        if payload.task_id is None:
            raise HTTPException(422, "请提供任务编号")
        bounded = settings.model_copy(update={"rag_chat_url": None, "rag_chat_model": "",
                                               "rag_top_k": min(settings.rag_top_k, 5),
                                               "rag_context_chars": min(settings.rag_context_chars, 4000)})
        return rag.ask(session, actor, token, payload, bounded).model_dump(mode="json")
    raise HTTPException(422, "工具不可用")
