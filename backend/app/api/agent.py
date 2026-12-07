from fastapi import APIRouter, BackgroundTasks, Request
from app.api.identity import AuthenticationResponses, CurrentActor, RequiredCookie, WRITE_OPENAPI
from app.api.tasks import TaskId
from app.db.dependencies import DatabaseSession
from app.schemas.agent import AgentRequest, RunReceipt, RunRead, RunStatus
from app.schemas.error import ErrorResponse, InputErrorResponse
from app.services import agent, agentcore_tasks

router = APIRouter(tags=["任务助手"], responses={**AuthenticationResponses,
    404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
    422: {"model": InputErrorResponse}, 503: {"model": ErrorResponse}})


@router.post("/agent/runs", response_model=RunReceipt, openapi_extra=WRITE_OPENAPI, status_code=202,
             summary="启动任务查询或创建提议预览，相同账号和请求编号去重")
def submit(payload: AgentRequest, request: Request, background: BackgroundTasks,
           actor: CurrentActor, token: RequiredCookie, session: DatabaseSession):
    settings = request.app.state.settings
    run_id, created = agent.reserve(session, actor, payload, settings)
    if created:
        execute = agentcore_tasks.execute if payload.planner == "agentcore" else agent.execute
        options = {"purpose": payload.purpose} if payload.planner == "agentcore" else {}
        background.add_task(execute, request.app.state.database.session_factory(),
                            settings, token, run_id, payload.question, **options)
    return {"id": run_id}


@router.get("/agent/runs/{id}", response_model=RunRead, summary="读取本人执行状态及当前权限下的结果")
def get_run(id: TaskId, actor: CurrentActor, session: DatabaseSession):
    return agent.read(session, actor, id)


@router.post("/agent/runs/{id}/cancel", response_model=RunStatus, openapi_extra=WRITE_OPENAPI,
             summary="取消本人执行，丢弃在途工具返回结果")
def cancel_run(id: TaskId, actor: CurrentActor, session: DatabaseSession):
    return agent.cancel(session, actor, id)
