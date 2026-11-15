from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import Settings


def create_app() -> FastAPI:
    """集中组装应用，便于测试及后续注册业务接口。"""
    settings = Settings()
    application = FastAPI(title=settings.app_name, version="0.1.0")
    # 当前只允许明确配置的前端来源发起 GET 跨域请求，不启用凭证。
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_credentials=False,
    )
    application.include_router(health_router)
    return application


app = create_app()
