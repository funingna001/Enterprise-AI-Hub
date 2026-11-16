from sqlalchemy import Engine, URL, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import DatabaseSettings


def create_database_engine(settings: DatabaseSettings) -> Engine:
    """创建连接管理器；真正取用连接时才访问 MySQL。"""
    # 分别传入连接字段，密码含 @、# 等字符时也不需要手动编码。
    url = URL.create(
        drivername="mysql+pymysql",
        username=settings.user,
        password=settings.password.get_secret_value(),
        host=settings.host,
        port=settings.port,
        database=settings.name,
        query={"charset": "utf8mb4"},
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        echo=False,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 5,
            "read_timeout": 5,
            "write_timeout": 5,
            # 只设置本次连接的时区，为后续统一保存 UTC 时间做准备。
            "init_command": "SET time_zone = '+00:00'",
        },
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """返回会话工厂；调用方负责关闭会话并显式提交或回滚。"""
    return sessionmaker(bind=engine, expire_on_commit=False)
