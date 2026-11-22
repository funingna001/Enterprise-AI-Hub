from typing import Annotated
from fastapi import APIRouter, Query, Request, Response
from app.api.identity import AuthenticationResponses, CurrentActor, RequiredCookie, WRITE_OPENAPI
from app.api.tasks import TaskId
from app.db.dependencies import DatabaseSession
from app.schemas.document import DocumentRead
from app.schemas.error import ErrorResponse, Pagination
from app.schemas.rag import Answer, Question, Source
from app.services import rag, task_documents
from app.services.rag_retrieval import open_source

router = APIRouter(tags=["知识问答"], responses={
    **AuthenticationResponses, 404: {"model": ErrorResponse, "description": "任务或来源不可访问"},
    503: {"model": ErrorResponse, "description": "数据库或模型服务不可用"},
})


@router.post("/rag/questions", response_model=Answer, openapi_extra=WRITE_OPENAPI,
             summary="基于当前可见的生效片段提问，按账号与请求编号去重",
             responses={409: {"model": ErrorResponse, "description": "重复请求冲突或来源变化"},
                        504: {"model": ErrorResponse, "description": "模型调用超时"}})
def ask(payload: Question, request: Request, actor: CurrentActor, token: RequiredCookie, session: DatabaseSession):
    return rag.ask(session, actor, token, payload, request.app.state.settings)


@router.get("/documents/{id}/versions/{number}/chunks/{ordinal}", response_model=Source,
            summary="打开当前可见的生效版本原文片段")
def source(id: TaskId, number: TaskId, ordinal: TaskId, actor: CurrentActor, session: DatabaseSession):
    return open_source(session, actor, id, number, ordinal)


@router.get("/tasks/{id}/documents", response_model=list[DocumentRead], summary="分页读取任务中当前可见的关联文档")
def links(id: TaskId, actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return task_documents.listing(session, actor, id, page)


@router.put("/tasks/{id}/documents/{document_id}", status_code=204, openapi_extra=WRITE_OPENAPI,
            responses={409: {"model": ErrorResponse}}, summary="关联可见文档到可编辑任务")
def attach(id: TaskId, document_id: TaskId, actor: CurrentActor, session: DatabaseSession):
    task_documents.change(session, actor, id, document_id, True)
    return Response(status_code=204)


@router.delete("/tasks/{id}/documents/{document_id}", status_code=204, openapi_extra=WRITE_OPENAPI,
               responses={409: {"model": ErrorResponse}}, summary="解除任务与文档的关联")
def detach(id: TaskId, document_id: TaskId, actor: CurrentActor, session: DatabaseSession):
    task_documents.change(session, actor, id, document_id, False)
    return Response(status_code=204)
