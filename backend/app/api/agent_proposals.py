from typing import Literal
from fastapi import APIRouter
from app.api.identity import AuthenticationResponses, CurrentActor, WRITE_OPENAPI
from app.api.tasks import TaskId
from app.db.dependencies import DatabaseSession
from app.schemas.agent_proposal import Submit, Decision, Receipt
from app.schemas.error import ErrorResponse
from app.services import agent_proposals as service

router = APIRouter(prefix="/agent/proposals", tags=["助手变更提议"], responses={
    **AuthenticationResponses, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
    503: {"model": ErrorResponse}})


@router.post("", response_model=Receipt, openapi_extra=WRITE_OPENAPI)
def propose(payload: Submit, actor: CurrentActor, session: DatabaseSession):
    return service.submit(session, actor, payload)


@router.get("/{id}", response_model=Receipt)
def get_proposal(id: TaskId, actor: CurrentActor, session: DatabaseSession):
    return service.expire(session, service.owned(session, actor, id))


@router.post("/{id}/{action}", response_model=Receipt, openapi_extra=WRITE_OPENAPI)
def decision(id: TaskId, action: Literal["confirm", "reject", "cancel", "execute"], payload: Decision,
             actor: CurrentActor, session: DatabaseSession):
    return service.decide(session, actor, id, action, payload.digest)
