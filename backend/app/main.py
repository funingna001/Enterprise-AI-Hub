from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DisconnectionError, OperationalError, SQLAlchemyError, TimeoutError

from app.api.departments import router as departments_router
from app.api.employees import router as employees_router
from app.api.health import router as health_router
from app.api.tasks import router as tasks_router
from app.core.config import Settings
from app.db.dependencies import DatabaseResources
from app.services.exceptions import AssigneeNotFoundError, TaskConflictError, TaskNotFoundError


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

    application = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
    application.state.database = database
    # 只向明确配置的来源开放业务 GET/POST/PATCH 和 JSON 请求头。
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )
    application.include_router(health_router)
    application.include_router(departments_router)
    application.include_router(employees_router)
    application.include_router(tasks_router)

    async def business_error(request: Request, error: Exception):
        codes = {TaskNotFoundError: 404, AssigneeNotFoundError: 422, TaskConflictError: 409}
        return JSONResponse(status_code=codes[type(error)], content={"detail": str(error)})

    for error_type in (TaskNotFoundError, AssigneeNotFoundError, TaskConflictError):
        application.add_exception_handler(error_type, business_error)

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, error: SQLAlchemyError):
        # 驱动原文可能包含 SQL、连接信息及输入，不直接返回给客户端。
        unavailable = isinstance(error, (OperationalError, TimeoutError, DisconnectionError))
        return JSONResponse(
            status_code=503 if unavailable else 500,
            content={"detail": "数据库暂不可用" if unavailable else "数据库操作失败"},
        )

    return application


app = create_app()
