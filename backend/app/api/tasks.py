from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.api.identity import WRITE_OPENAPI, AuthenticationResponses, CurrentActor
from app.db.dependencies import DatabaseSession
from app.schemas.error import ErrorResponse, InputErrorResponse, Pagination
from app.schemas.task import (
    CommentCreate, CommentRead, HistoryRead, TaskArchive, TaskAssigneeUpdate, TaskCreate, TaskEdit,
    TaskFilters, TaskListQuery, TaskRead, TaskStats, TaskStatusUpdate,
)
from app.services import tasks


router = APIRouter(tags=["tasks"], responses={**AuthenticationResponses, 503: {"model": ErrorResponse}})


TaskId = Annotated[int, Path(gt=0, le=2147483647)]
ActivityPage = Annotated[Pagination, Query()]
TASK_ERRORS = {404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}}


@router.get("/tasks", response_model=list[TaskRead], summary="查找当前可见任务，按 ID 升序分页",
            description="默认查询未归档任务；所有筛选取交集，先过滤再分页。")
def get_tasks(actor: CurrentActor, session: DatabaseSession, query: Annotated[TaskListQuery, Query()]):
    return tasks.list_tasks(session, actor, query)


# 静态路径必须先于 /tasks/{id} 注册，避免 stats 被当成任务 ID 校验。
@router.get(
    "/tasks/stats", response_model=TaskStats, summary="按状态和负责人统计任务",
    description=(
        "统计全部匹配任务，不受列表分页影响；status 与 assignee_id 同时提供时取交集。"
        "默认统计当前角色可见的未归档任务；关键词、截止日期、逾期和归档筛选与列表相同。"
        "total 等于 todo、in_progress、done 之和。unassigned=true 只查询未分配任务，不能同时指定 assignee_id。"
    ),
    responses={422: {"model": InputErrorResponse}, 500: {"model": ErrorResponse}},
)
def get_task_stats(actor: CurrentActor, session: DatabaseSession, query: Annotated[TaskFilters, Query()]):
    return tasks.get_task_stats(session, actor, query)


@router.get(
    "/tasks/{id}", response_model=TaskRead, summary="读取任务详情",
    responses={404: {"model": ErrorResponse}},
)
def get_task(actor: CurrentActor, session: DatabaseSession, id: Annotated[int, Path(gt=0, le=2147483647)]):
    return tasks.get_task(session, actor, id)


@router.patch(
    "/tasks/{id}/status", response_model=TaskRead, summary="更新任务状态",
    openapi_extra=WRITE_OPENAPI,
    description="仅修改 status；允许三个合法状态之间切换，重复设置相同状态仍返回 200。",
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": InputErrorResponse},
    },
)
def patch_task_status(
    payload: TaskStatusUpdate,
    actor: CurrentActor, session: DatabaseSession,
    id: Annotated[int, Path(gt=0, le=2147483647)],
):
    return tasks.update_task_status(session, actor, id, payload)


@router.patch(
    "/tasks/{id}/assignee", response_model=TaskRead, summary="分配或清空任务负责人",
    openapi_extra=WRITE_OPENAPI,
    description="必须提供 assignee_id；分配后任务归入负责人所在部门，清空后保留现有部门。重复设置返回 200。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}},
)
def patch_task_assignee(
    payload: TaskAssigneeUpdate, actor: CurrentActor, session: DatabaseSession,
    id: Annotated[int, Path(gt=0, le=2147483647)],
):
    return tasks.update_task_assignee(session, actor, id, payload)


@router.post(
    "/tasks", response_model=TaskRead, status_code=201, summary="创建任务",
    openapi_extra=WRITE_OPENAPI,
    responses={
        409: {"model": ErrorResponse},
        422: {"model": InputErrorResponse, "description": "输入校验失败或负责人不存在"},
    },
)
def post_task(payload: TaskCreate, actor: CurrentActor, session: DatabaseSession, response: Response):
    task = tasks.create_task(session, actor, payload)
    response.headers["Location"] = f"/tasks/{task.id}"
    return task


@router.patch("/tasks/{id}", response_model=TaskRead, summary="部分编辑任务",
              description="组织管理员或部门负责人在权限范围内编辑。省略保留原值，描述、截止日期、负责人允许 null。"
                          "归档任务需先恢复。状态使用单独的状态接口。",
              openapi_extra=WRITE_OPENAPI, responses=TASK_ERRORS)
def edit_task(id: TaskId, payload: TaskEdit, actor: CurrentActor, session: DatabaseSession):
    return tasks.edit_task(session, actor, id, payload)


@router.patch("/tasks/{id}/archive", response_model=TaskRead, summary="归档或恢复任务，保留业务状态及协作记录",
              openapi_extra=WRITE_OPENAPI, responses=TASK_ERRORS)
def archive_task(id: TaskId, payload: TaskArchive, actor: CurrentActor, session: DatabaseSession):
    return tasks.archive_task(session, actor, id, payload.archived)


@router.get("/tasks/{id}/comments", response_model=list[CommentRead], summary="读取可见任务的评论，最新在前",
            responses={404: {"model": ErrorResponse}})
def get_comments(id: TaskId, actor: CurrentActor, session: DatabaseSession, page: ActivityPage):
    return tasks.list_comments(session, actor, id, page)


@router.post("/tasks/{id}/comments", response_model=CommentRead, status_code=201, summary="以当前登录账号发表评论",
             description="可见且未归档的任务允许评论。评论发表后保留原文。",
             openapi_extra=WRITE_OPENAPI, responses=TASK_ERRORS)
def post_comment(id: TaskId, payload: CommentCreate, actor: CurrentActor, session: DatabaseSession):
    return tasks.add_comment(session, actor, id, payload)


@router.get("/tasks/{id}/history", response_model=list[HistoryRead], summary="读取可见任务的字段变更，最新在前",
            responses={404: {"model": ErrorResponse}})
def get_history(id: TaskId, actor: CurrentActor, session: DatabaseSession, page: ActivityPage):
    return tasks.list_history(session, actor, id, page)


@router.delete(
    "/tasks/{id}", status_code=204, response_class=Response, summary="删除本组织任务",
    openapi_extra=WRITE_OPENAPI,
    responses={404: {"model": ErrorResponse}},
)
def delete_task(actor: CurrentActor, session: DatabaseSession, id: Annotated[int, Path(gt=0, le=2147483647)]):
    tasks.delete_task(session, actor, id)
    return Response(status_code=204)
