from fastapi import APIRouter

from app.schemas.health import HealthResponse


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="应用健康检查")
def get_health() -> HealthResponse:
    """确认应用能够响应请求；此接口不访问数据库。"""
    return HealthResponse(status="ok", service="enterprise-ai-hub")
