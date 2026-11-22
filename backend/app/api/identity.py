from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from fastapi.security import APIKeyCookie

from app.core.security import SESSION_COOKIE, csrf_matches
from app.db.dependencies import DatabaseSession
from app.schemas.error import ErrorResponse, Pagination
from app.schemas.identity import AccountCreate, AccountRead, AccountUpdate, AuditRead, CurrentUser, LoginInput
from app.services import identity
from app.services.audit import list_audit, record_failure
from app.services.authorization import Actor
from app.services.exceptions import AuthenticationError, PermissionDeniedError

cookie_scheme = APIKeyCookie(name=SESSION_COOKIE, scheme_name="SessionCookie", auto_error=False)
Cookie = Annotated[str | None, Depends(cookie_scheme)]


def require_cookie(token: Cookie) -> str:
    if token is None:
        raise AuthenticationError("请先登录")
    return token


RequiredCookie = Annotated[str, Depends(require_cookie)]
AuthenticationResponses = {
    401: {"model": ErrorResponse, "description": "未登录或会话已失效"},
    403: {"model": ErrorResponse, "description": "权限或请求来源校验失败"},
}
WRITE_OPENAPI = {"parameters": [{
    "name": "X-CSRF-Token", "in": "header", "required": True,
    "description": "从登录响应或 GET /auth/me 取得，随同会话 Cookie 发送。",
    "schema": {"type": "string"},
}]}
router = APIRouter(tags=["identity"], responses={503: {"model": ErrorResponse}})
protected = APIRouter(tags=["identity"], responses=AuthenticationResponses)
AccountId = Annotated[int, Path(gt=0, le=2147483647)]


def check_origin(request: Request):
    origin = request.headers.get("origin")
    if origin is not None:
        settings = request.app.state.settings
        allowed = {str(request.base_url).rstrip("/"), *settings.cors_origins}
        if origin not in allowed or origin == "*":
            raise PermissionDeniedError("请求来源不受信任")


def resolve_actor(request: Request, token: RequiredCookie, session: DatabaseSession) -> Actor:
    writing = request.method in {"POST", "PATCH", "DELETE", "PUT"}
    actor, _ = identity.authenticate(session, token, lock=writing)
    if writing:
        try:
            check_origin(request)
            if not csrf_matches(token, request.headers.get("X-CSRF-Token")):
                raise PermissionDeniedError("请求校验已失效，请刷新页面后重试")
        except PermissionDeniedError:
            session.rollback()
            record_failure(session, actor, "request", "csrf", None, "denied")
            raise
    return actor


CurrentActor = Annotated[Actor, Depends(resolve_actor)]


def no_store(response):
    response.headers["Cache-Control"] = "no-store"


@router.post("/auth/login", response_model=CurrentUser, responses=AuthenticationResponses, summary="登录并建立会话")
def login(payload: LoginInput, request: Request, response: Response, session: DatabaseSession):
    check_origin(request)
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json":
        raise PermissionDeniedError("登录请求必须使用 JSON")
    settings = request.app.state.settings
    current, token = identity.login(session, payload, settings.auth_session_seconds, request.cookies.get(SESSION_COOKIE))
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, secure=settings.app_env == "production",
        samesite="strict", max_age=settings.auth_session_seconds, path="/",
    )
    no_store(response)
    return current


@protected.get("/auth/me", response_model=CurrentUser, summary="读取当前用户及权限")
def me(response: Response, token: RequiredCookie, session: DatabaseSession):
    _, current = identity.authenticate(session, token)
    no_store(response)
    return current


@protected.post("/auth/logout", status_code=204, response_class=Response, summary="撤销会话并退出登录",
                openapi_extra=WRITE_OPENAPI)
def logout(request: Request, actor: CurrentActor, session: DatabaseSession, token: Cookie):
    identity.logout(session, actor, token)
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True,
        secure=request.app.state.settings.app_env == "production", samesite="strict",
    )
    no_store(response)
    return response


@protected.get("/accounts", response_model=list[AccountRead], summary="分页查询本组织账号")
def get_accounts(actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return identity.list_accounts(session, actor, page)


@protected.post("/accounts", response_model=AccountRead, status_code=201, summary="创建本组织账号",
                responses={409: {"model": ErrorResponse}}, openapi_extra=WRITE_OPENAPI)
def post_account(payload: AccountCreate, actor: CurrentActor, session: DatabaseSession):
    return identity.create_account(session, actor, payload)


@protected.patch("/accounts/{id}", response_model=AccountRead, summary="修改角色、启用状态或员工绑定",
                 responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
                 openapi_extra=WRITE_OPENAPI)
def patch_account(payload: AccountUpdate, actor: CurrentActor, session: DatabaseSession, id: AccountId):
    return identity.update_account(session, actor, id, payload)


@protected.get("/audit-logs", response_model=list[AuditRead], summary="分页查询本组织操作审计")
def get_audit_logs(actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return list_audit(session, actor, page)
