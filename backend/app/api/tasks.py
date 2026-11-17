from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.db.dependencies import DatabaseSession
from app.schemas.error import ErrorResponse, InputErrorResponse
from app.schemas.task import TaskCreate, TaskListQuery, TaskRead, TaskStatusUpdate
from app.services import tasks


router = APIRouter(tags=["tasks"], responses={503: {"model": ErrorResponse}})


@router.get("/tasks", response_model=list[TaskRead], summary="按状态和负责人筛选任务并分页")
def get_tasks(session: DatabaseSession, query: Annotated[TaskListQuery, Query()]):
    return tasks.list_tasks(session, query)


@router.get(
    "/tasks/{id}", response_model=TaskRead, summary="读取任务详情",
    responses={404: {"model": ErrorResponse}},
)
def get_task(session: DatabaseSession, id: Annotated[int, Path(gt=0, le=2147483647)]):
    return tasks.get_task(session, id)


@router.patch(
    "/tasks/{id}/status", response_model=TaskRead, summary="更新任务状态",
    description="仅修改 status；允许三个合法状态之间切换，重复设置相同状态仍返回 200。",
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": InputErrorResponse},
    },
)
def patch_task_status(
    payload: TaskStatusUpdate,
    session: DatabaseSession,
    id: Annotated[int, Path(gt=0, le=2147483647)],
):
    return tasks.update_task_status(session, id, payload)


@router.post(
    "/tasks", response_model=TaskRead, status_code=201, summary="创建任务",
    responses={
        409: {"model": ErrorResponse},
        422: {"model": InputErrorResponse, "description": "输入校验失败或负责人不存在"},
    },
)
def post_task(payload: TaskCreate, session: DatabaseSession, response: Response):
    task = tasks.create_task(session, payload)
    response.headers["Location"] = f"/tasks/{task.id}"
    return task
