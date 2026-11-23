from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DisconnectionError, OperationalError, SQLAlchemyError, TimeoutError

from app.api.departments import router as departments_router
from app.api.employees import router as employees_router
from app.api.health import router as health_router
from app.api.identity import protected as protected_identity_router, router as identity_router
from app.api.tasks import router as tasks_router
from app.api.rag import router as rag_router
from app.api.agent_proposals import router as proposal_router
from app.api.agent import router as agent_router
from app.api.documents import router as documents_router
from app.core.config import Settings
from app.core.observability import RequestLogMiddleware, error_location
from app.db.dependencies import DatabaseResources
from app.services.exceptions import (
    AccountConflictError, AccountNotFoundError, AuthenticationError, EmployeeReferenceError, PermissionDeniedError,
    AssigneeNotFoundError, DepartmentConflictError, DepartmentNotFoundError,
    DepartmentReferenceError, EmployeeConflictError, EmployeeNotFoundError,
    TaskConflictError, TaskInputError, TaskNotFoundError,
)


def create_app() -> FastAPI:
    """集中组装应用，便于测试及后续注册业务接口。"""
    settings = Settings()
    database = DatabaseResources()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            database.dispose()

    application = FastAPI(title=settings.app_name, version="0.9.0", lifespan=lifespan,
                          description="API 响应头 X-Request-ID 可用于关联服务日志。")
    application.state.database = database
    application.state.settings = settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[origin for origin in settings.cors_origins if origin != "*"],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        expose_headers=["X-Request-ID"],
        allow_credentials=True,
    )
    application.include_router(health_router)
    application.include_router(identity_router)
    application.include_router(protected_identity_router)
    application.include_router(departments_router)
    application.include_router(employees_router)
    application.include_router(tasks_router)
    application.include_router(documents_router)
    application.include_router(rag_router)
    application.include_router(agent_router)
    application.include_router(proposal_router)

    application.add_middleware(RequestLogMiddleware)

    codes = {
        AuthenticationError: 401, PermissionDeniedError: 403,
        AccountNotFoundError: 404, AccountConflictError: 409, EmployeeReferenceError: 422,
        TaskNotFoundError: 404, AssigneeNotFoundError: 422, TaskInputError: 422, TaskConflictError: 409,
        DepartmentNotFoundError: 404, EmployeeNotFoundError: 404,
        DepartmentReferenceError: 422, DepartmentConflictError: 409, EmployeeConflictError: 409,
    }

    async def business_error(request: Request, error: Exception):
        return JSONResponse(status_code=codes[type(error)], content={"detail": str(error)})

    for error_type in codes:
        application.add_exception_handler(error_type, business_error)

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        # FastAPI validation errors can otherwise echo an entire credential-bearing request.
        detail = []
        for item in error.errors():
            entry = {key: item[key] for key in ("type", "loc", "msg") if key in item}
            if item["type"] == "extra_forbidden":
                entry["loc"] = item["loc"][:1]
            numeric_context = {key: value for key, value in item.get("ctx", {}).items()
                               if isinstance(value, (int, float))}
            if numeric_context:
                entry["ctx"] = numeric_context
            detail.append(entry)
        return JSONResponse(status_code=422, content={"detail": detail})

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, error: SQLAlchemyError):
        request.state.error_trace = error_location(error)
        # 驱动原文可能包含 SQL、连接信息及输入，不直接返回给客户端。
        unavailable = isinstance(error, (OperationalError, TimeoutError, DisconnectionError))
        return JSONResponse(
            status_code=503 if unavailable else 500,
            content={"detail": "数据库暂不可用" if unavailable else "数据库操作失败"},
        )

    build_openapi = application.openapi

    def openapi():
        schema = build_openapi()
        for path in schema["paths"].values():
            for operation in path.values():
                for response in operation.get("responses", {}).values():
                    response.setdefault("headers", {})["X-Request-ID"] = {
                        "description": "本次 HTTP 请求的日志编号", "schema": {"type": "string"}
                    }
        return schema

    application.openapi = openapi
    return application


app = create_app()
