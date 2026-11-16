from collections.abc import Iterator
from threading import Lock
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import DatabaseSettings
from app.db.session import create_database_engine, create_session_factory


class DatabaseResources:
    """每个应用复用一个连接池，按需初始化，健康检查无需数据库配置。"""

    def __init__(self) -> None:
        self._lock = Lock()
        self.engine = None
        self.factory = None

    def session_factory(self):
        with self._lock:
            if self.factory is None:
                self.engine = create_database_engine(DatabaseSettings())
                self.factory = create_session_factory(self.engine)
            return self.factory

    def dispose(self) -> None:
        with self._lock:
            if self.engine is not None:
                self.engine.dispose()
            self.engine = None
            self.factory = None


def get_session(request: Request) -> Iterator[Session]:
    try:
        factory = request.app.state.database.session_factory()
    except ValidationError:
        raise HTTPException(status_code=503, detail="数据库配置不可用，请检查本地配置") from None
    # 读请求关闭时回滚只读事务；写请求由 service 显式提交，异常时回滚。
    with factory() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session)]
