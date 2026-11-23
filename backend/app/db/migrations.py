"""受保护的 Alembic 操作；MySQL DDL 不承诺事务整体回滚。"""
import hashlib
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import MetaData, inspect, text

from app.db.baseline import BASELINE_REVISION, baseline_metadata
from app.db.initialize import SchemaMismatchError, plan_initialization
from app.db.base import Base
from app.db.knowledge_v4 import TABLES as KNOWLEDGE_TABLES
from app.db.rag_v5 import TABLES as RAG_TABLES
from app.db.agent_v6 import TABLES as AGENT_TABLES
from app.db.proposals_v7 import TABLES as PROPOSAL_TABLES

BACKEND = Path(__file__).resolve().parents[2]


class MigrationSafetyError(ValueError):
    pass


def check_table_grants(connection, requirements):
    schema = connection.engine.url.database.upper()
    # MySQL's official container escapes literal underscores in database-level grants.
    schema_grants = {"*.*", schema + ".*", schema.replace("_", r"\_") + ".*"}
    rows = connection.exec_driver_sql("SHOW GRANTS FOR CURRENT_USER()").scalars()
    grants = []
    for row in rows:
        privileges, separator, scope = row.upper().partition(" ON ")
        if separator:
            grants.append((scope.split(" TO ", 1)[0].replace("`", ""),
                           privileges.removeprefix("GRANT ").split(", ")))
    missing = []
    for table, privileges in requirements.items():
        granted = {privilege for scope, values in grants
                   if scope in schema_grants or scope == f"{schema}.{table.upper()}"
                   for privilege in values}
        if "ALL PRIVILEGES" not in granted:
            missing.extend(f"{table}:{value}" for value in sorted(set(privileges) - granted))
    if missing:
        raise MigrationSafetyError("当前迁移账号缺少表级权限 " + ", ".join(missing) + "。未执行本版本 DDL。")


def migration_config(*, script_location=None, output_buffer=None):
    cfg = Config(str(BACKEND / "alembic.ini"), output_buffer=output_buffer)
    if script_location is not None:
        cfg.set_main_option("script_location", str(script_location).replace("%", "%%"))
    cfg.attributes["safe_entrypoint"] = True
    return cfg


def inspect_target(connection, cfg):
    # 先验证服务器类型/版本/系统库保护，再读取版本；不把未来迁移锁死在三表白名单。
    plan_initialization(connection, metadata=MetaData())
    tables = set(inspect(connection).get_table_names())
    heads = MigrationContext.configure(connection).get_current_heads()
    script = ScriptDirectory.from_config(cfg)
    if len(heads) > 1:
        raise MigrationSafetyError("当前数据库存在多个迁移分支，需人工核对。")
    for revision in heads:
        script.get_revision(revision)  # 未知版本必须停止，不能强行 stamp。
    if not heads:
        if tables - {"departments", "employees", "tasks", "alembic_version"}:
            raise MigrationSafetyError("未登记目标包含基线以外的表，需人工核对，未登记或修改。")
        missing = plan_initialization(connection, metadata=baseline_metadata())
    elif heads == (BASELINE_REVISION,):
        missing = plan_initialization(connection, metadata=baseline_metadata())
    elif heads == ("0002_identity",):
        missing = plan_initialization(connection, metadata=Base.metadata,
                                      omit_tables=("task_comments", "task_history", *KNOWLEDGE_TABLES, *RAG_TABLES, *AGENT_TABLES, *PROPOSAL_TABLES),
                                      omit_columns={"tasks": ("updated_at", "archived_at")})
    elif heads == ("0003_task_collaboration",):
        missing = plan_initialization(connection, metadata=Base.metadata, omit_tables=(*KNOWLEDGE_TABLES, *RAG_TABLES, *AGENT_TABLES, *PROPOSAL_TABLES))
    elif heads == ("0004_knowledge_documents",):
        missing = plan_initialization(connection, metadata=Base.metadata, omit_tables=(*RAG_TABLES, *AGENT_TABLES, *PROPOSAL_TABLES))
    elif heads == ("0005_rag",):
        missing = plan_initialization(connection, metadata=Base.metadata, omit_tables=(*AGENT_TABLES, *PROPOSAL_TABLES))
    elif heads == ("0006_agent_runs",):
        missing = plan_initialization(connection, metadata=Base.metadata, omit_tables=PROPOSAL_TABLES)
    elif heads == (script.get_current_head(),):
        missing = plan_initialization(connection, metadata=Base.metadata)
    else:
        # 中间版本可能尚不具有当前 ORM 字段，不能据此阻止合法的后续 upgrade。
        missing = []
    return {"tables": sorted(tables), "missing": missing, "current": list(heads), "head": script.get_current_head()}


def run_migration(engine, operation, *, target, revision="head", apply=False, script_location=None):
    if target not in {"dev", "test"}:
        raise MigrationSafetyError("必须明确选择 dev 或 test 目标。")
    database = engine.url.database or ""
    if target == "test" and not database.casefold().endswith("_test"):
        raise MigrationSafetyError("测试迁移仅允许 _test 库。")
    if target == "dev" and not database.casefold().endswith("_dev"):
        raise MigrationSafetyError("开发迁移仅允许 _dev 库。")
    if operation not in {"status", "plan", "baseline", "upgrade", "downgrade"}:
        raise MigrationSafetyError("不支持的迁移操作。")
    mutating = operation in {"baseline", "upgrade", "downgrade"}
    if mutating and not apply:
        raise MigrationSafetyError("写入迁移必须显式指定 --apply。")
    if operation == "downgrade" and (target != "test" or revision in {"base", "-1", "0000"}):
        raise MigrationSafetyError("本阶段只允许测试库回退到明确的已有版本，禁止回退三表基线至 base。")
    cfg = migration_config(script_location=script_location)
    with engine.connect() as connection:
        actual = connection.execute(text("SELECT DATABASE()")).scalar_one()
        if actual is None or actual.casefold() != database.casefold():
            raise MigrationSafetyError("实际连接库与配置不符，操作已停止。")
        lock_name = "eah_init_" + hashlib.sha256(database.encode()).hexdigest()[:32]
        locked = False
        try:
            if mutating:
                locked = connection.execute(text("SELECT GET_LOCK(:name, 5)"), {"name": lock_name}).scalar_one() == 1
                if not locked:
                    raise MigrationSafetyError("另一个迁移、初始化或填充正在运行。")
            state = inspect_target(connection, cfg)
            if not mutating:
                return state
            if operation == "baseline":
                if state["missing"]:
                    raise MigrationSafetyError("三表不完整，不能登记基线；新空库请执行 upgrade。")
                if state["current"] and state["current"] != [BASELINE_REVISION]:
                    raise MigrationSafetyError("数据库已有其他版本，不能覆盖版本记录。")
            elif operation == "upgrade" and not state["current"]:
                if any(name in state["tables"] for name in ("departments", "employees", "tasks")):
                    raise MigrationSafetyError("已有业务表尚未登记基线，请先完成结构检查及 baseline。")
            if state["current"] and state["missing"]:
                raise MigrationSafetyError("已登记版本缺少业务表，请先核对结构。")
            if operation == "downgrade":
                ScriptDirectory.from_config(cfg).get_revision(revision)
                if not state["current"]:
                    raise MigrationSafetyError("未登记版本，不能回退。")
            connection.commit()  # 结束预检查事务；命名锁仍在同一物理连接上。
            cfg.attributes["connection"] = connection
            if operation == "baseline":
                command.stamp(cfg, BASELINE_REVISION)
            elif operation == "upgrade":
                command.upgrade(cfg, revision)
            else:
                command.downgrade(cfg, revision)
            connection.commit()
            result = inspect_target(connection, cfg)
            if result["missing"]:
                raise SchemaMismatchError("迁移后业务结构不完整，请人工核对，不自动重建。")
            return result
        finally:
            connection.rollback()
            if locked:
                connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})


def preview_sql(revision="head", *, output_buffer=None):
    cfg = migration_config(output_buffer=output_buffer)
    command.upgrade(cfg, revision, sql=True)
