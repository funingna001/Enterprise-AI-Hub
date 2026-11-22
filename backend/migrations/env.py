"""仅经受保护的 scripts.migrate 入口运行，不从 ini 保存或打印连接凭据。"""
from alembic import context
from app.db.base import Base
from app import models  # 注册当前 metadata，供未来审核 autogenerate 使用。

config = context.config
if not config.attributes.get("safe_entrypoint"):
    raise RuntimeError("请使用 python -m scripts.migrate --target dev|test；禁止绕过目标保护直接运行 Alembic。")

if context.is_offline_mode():
    context.configure(dialect_name="mysql", target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    connection = config.attributes["connection"]
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
