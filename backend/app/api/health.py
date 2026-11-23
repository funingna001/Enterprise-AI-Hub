from functools import lru_cache

from alembic.script import ScriptDirectory
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.observability import error_location
from app.db.dependencies import DatabaseSession
from app.db.migrations import migration_config
from app.schemas.health import HealthResponse, ReadinessError, ReadyResponse


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="应用健康检查")
def get_health() -> HealthResponse:
    """确认应用能够响应请求；此接口不访问数据库。"""
    return HealthResponse(status="ok", service="enterprise-ai-hub")


@lru_cache(maxsize=1)
def migration_head():
    return ScriptDirectory.from_config(migration_config()).get_current_head()


@router.get("/ready", response_model=ReadyResponse, summary="检查 API 数据库依赖",
            responses={503: {"model": ReadinessError, "description": "数据库或迁移版本未就绪"}})
def readiness(request: Request, session: DatabaseSession) -> ReadyResponse:
    """检查 API 所用连接和迁移版本。模型和 worker 的功能验收单独运行。"""
    try:
        versions = session.scalars(text("SELECT version_num FROM alembic_version")).all()
    except SQLAlchemyError as error:
        request.state.error_trace = error_location(error)
        raise HTTPException(503, "数据库未就绪") from None
    if versions != [migration_head()]:
        raise HTTPException(503, "数据库迁移版本未就绪")
    return ReadyResponse(status="ready")
