from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


# 从当前文件定位项目根目录，避免切换启动目录后找不到 .env。
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """环境变量优先于 .env；未配置时使用开发默认值。"""

    app_name: str = "Enterprise AI Hub"
    app_env: Literal["development", "test", "production"] = "development"
    # 来源必须包含协议、主机和端口；环境变量使用 JSON 数组覆盖此列表。
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
