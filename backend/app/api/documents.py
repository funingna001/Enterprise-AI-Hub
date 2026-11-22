from typing import Annotated
from urllib.parse import quote
from fastapi import APIRouter, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool
from app.api.identity import AuthenticationResponses, CurrentActor, WRITE_OPENAPI
from app.db.dependencies import DatabaseSession
from app.schemas.document import DocumentDetail, DocumentRead, Scope, ScopeUpdate
from app.schemas.error import Pagination
from app.services import documents

router = APIRouter(prefix="/documents", tags=["知识文档"], responses=AuthenticationResponses)
UPLOAD = {**WRITE_OPENAPI, "requestBody": {"required": True, "content": {
    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}}


async def read_upload(request):
    data = bytearray()
    async for block in request.stream():
        if len(data) + len(block) > documents.MAX_BYTES:
            raise HTTPException(413, "文件超过 2 MiB")
        data.extend(block)
    return bytes(data)


@router.post("", status_code=201, response_model=DocumentDetail, openapi_extra=UPLOAD, summary="上传 UTF-8 文档（最大 2 MiB）")
async def create(request: Request, actor: CurrentActor, session: DatabaseSession, filename: str, scope: Scope = "private"):
    data = await read_upload(request)
    return await run_in_threadpool(documents.upload, session, actor, filename, data, scope)


@router.get("", response_model=list[DocumentRead], summary="分页列出当前可见文档")
def listing(actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return documents.listing(session, actor, page)


@router.get("/{id}", response_model=DocumentDetail, summary="查看版本、处理进度和失败原因")
def detail(id: int, actor: CurrentActor, session: DatabaseSession):
    return documents.detail(session, actor, documents.find(session, actor, id))


@router.post("/{id}/versions", response_model=DocumentDetail, status_code=201, openapi_extra=UPLOAD, summary="上传新版本")
async def add_version(id: int, filename: str, request: Request, actor: CurrentActor, session: DatabaseSession):
    data = await read_upload(request)
    return await run_in_threadpool(documents.upload, session, actor, filename, data, None, id)


@router.patch("/{id}", response_model=DocumentDetail, openapi_extra=WRITE_OPENAPI, summary="修改访问范围")
def patch(id: int, payload: ScopeUpdate, actor: CurrentActor, session: DatabaseSession):
    return documents.change_scope(session, actor, id, payload.scope)


@router.get("/{id}/versions/{number}/download", response_class=Response, summary="下载指定版本原文",
            responses={200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}})
def download(id: int, number: int, actor: CurrentActor, session: DatabaseSession):
    row = documents.version(session, documents.find(session, actor, id), number)
    return Response(row.original, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row.filename, safe="")})


@router.post("/{id}/versions/{number}/retry", response_model=DocumentDetail, openapi_extra=WRITE_OPENAPI, summary="重试失败版本")
def retry(id: int, number: int, actor: CurrentActor, session: DatabaseSession):
    return documents.retry(session, actor, id, number)


@router.delete("/{id}", status_code=204, openapi_extra=WRITE_OPENAPI, summary="删除文档及其版本、片段和索引")
def delete(id: int, actor: CurrentActor, session: DatabaseSession):
    documents.remove(session, actor, id)
    return Response(status_code=204)
