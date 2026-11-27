from fastapi import HTTPException
from app.schemas.agent import TaskQuery
from app.schemas.task import TaskFilters, TaskListQuery
from app.schemas.rag import Question
from app.services import tasks, rag


def invoke(name, arguments, session, actor, token, settings):
    if name == "my_tasks":
        query = TaskQuery.model_validate(arguments)
        if actor.employee_id is None:
            raise HTTPException(422, "当前账号尚未绑定员工")
        return [item.model_dump(mode="json") for item in tasks.list_tasks(
            session, actor, TaskListQuery(assignee_id=actor.employee_id, status="todo", limit=query.limit))]
    if name == "task_stats":
        TaskQuery.model_validate(arguments)
        return tasks.get_task_stats(session, actor, TaskFilters()).model_dump(mode="json")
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
