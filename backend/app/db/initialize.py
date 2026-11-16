import hashlib
import re

from sqlalchemy import CheckConstraint, Connection, Engine, String, UniqueConstraint, inspect, text

from app.db.base import Base
from app.models import Department, Employee, Task  # 导入模型以注册 metadata。


class SchemaMismatchError(ValueError):
    """已有结构不兼容时停止，绝不自动修改已有表。"""


def normalize_sql(value: object) -> str:
    """消除 MySQL 反射添加的括号、字符集前缀等等价格式。"""
    value = re.sub(r"_utf8mb4\s*", "", str(value), flags=re.IGNORECASE)
    parts = re.split(r"('(?:''|[^'])*')", value)
    return "".join(
        part[1:-1] if index % 2 else re.sub(r"[\s`\"()]", "", part.lower())
        for index, part in enumerate(parts)
    )


def validate_existing_table(connection: Connection, inspector, table) -> None:
    """比较列、约束及必要索引；差异只报告，不执行 ALTER。"""
    def reject(detail: str) -> None:
        raise SchemaMismatchError(f"{table.name}：{detail}；未修改已有结构。")

    columns = {column["name"]: column for column in inspector.get_columns(table.name)}
    if set(columns) != set(table.columns.keys()):
        reject("字段集合不一致")
    for expected in table.columns:
        actual = columns[expected.name]
        expected_type = str(expected.type.compile(dialect=connection.dialect)).lower()
        actual_type = str(actual["type"].compile(dialect=connection.dialect)).lower()
        # 非默认排序规则的列会额外显式反射出相同字符集。
        actual_type = re.sub(r" character set utf8mb4\b", "", actual_type)
        # MySQL 反射会显式返回继承自表的排序规则，模型可省略此重复配置。
        if isinstance(expected.type, String) and expected.type.collation is None:
            expected_type += " collate " + table.dialect_options["mysql"]["collate"].lower()
        if expected_type != actual_type or expected.nullable != actual["nullable"]:
            reject(f"字段 {expected.name} 的类型或可空性不一致")
        if actual.get("computed") or actual.get("identity"):
            reject(f"字段 {expected.name} 含未声明的生成规则")
        default = expected.server_default.arg if expected.server_default is not None else None
        if normalize_sql(default) != normalize_sql(actual.get("default")):
            reject(f"字段 {expected.name} 的默认值不一致")
        if expected.primary_key and not actual.get("autoincrement"):
            reject("主键不是自增字段")
    if inspector.get_pk_constraint(table.name)["constrained_columns"] != ["id"]:
        reject("主键不一致")

    expected_foreign_keys = {
        (tuple(fk.column_keys), tuple(element.column.table.name for element in fk.elements),
         tuple(element.column.name for element in fk.elements), fk.ondelete or "RESTRICT",
         fk.onupdate or "RESTRICT")
        for fk in table.foreign_key_constraints
    }
    actual_foreign_keys = {
        (tuple(fk["constrained_columns"]), (fk["referred_table"],),
         tuple(fk["referred_columns"]), fk.get("options", {}).get("ondelete", "RESTRICT"),
         fk.get("options", {}).get("onupdate", "RESTRICT"))
        for fk in inspector.get_foreign_keys(table.name)
    }
    if expected_foreign_keys != actual_foreign_keys:
        reject("外键或删除规则不一致")
    if any(fk.get("referred_schema") not in (None, connection.engine.url.database)
           for fk in inspector.get_foreign_keys(table.name)):
        reject("外键引用了其他数据库")

    actual_indexes = inspector.get_indexes(table.name)
    actual_unique = {
        tuple(item["column_names"]) for item in inspector.get_unique_constraints(table.name)
    }
    expected_unique = {
        tuple(column.name for column in constraint.columns)
        for constraint in table.constraints if isinstance(constraint, UniqueConstraint)
    }
    if actual_unique != expected_unique:
        reject("唯一约束不一致")
    for index in table.indexes:
        if not any(
            tuple(item["column_names"]) == tuple(column.name for column in index.columns)
            and bool(item.get("unique")) == bool(index.unique) for item in actual_indexes
        ):
            reject(f"缺少必要索引 {index.name}")
    actual_checks = inspector.get_check_constraints(table.name)
    expected_checks = {
        constraint.name: normalize_sql(constraint.sqltext)
        for constraint in table.constraints if isinstance(constraint, CheckConstraint)
    }
    if {item["name"]: normalize_sql(item["sqltext"]) for item in actual_checks} != expected_checks:
        reject("CHECK 约束不一致")
    # Inspector 不暴露 ENFORCED 状态，直接查询元数据确认约束没有被禁用。
    enforced = connection.execute(text(
        "SELECT ENFORCED FROM information_schema.TABLE_CONSTRAINTS "
        "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = :table "
        "AND CONSTRAINT_TYPE = 'CHECK'"
    ), {"table": table.name}).scalars().all()
    if any(value != "YES" for value in enforced):
        reject("CHECK 约束未启用")
    options = {key.replace(" ", "_"): value for key, value in inspector.get_table_options(table.name).items()}
    if str(options.get("mysql_engine")).lower() != "innodb":
        reject("存储引擎不是 InnoDB")
    if options.get("mysql_default_charset") != "utf8mb4" or options.get("mysql_collate") != "utf8mb4_unicode_ci":
        reject("字符集或排序规则不一致")


def plan_initialization(connection: Connection) -> list[str]:
    """先完整检查所有已有同名对象，全部兼容后才返回缺失表。"""
    if connection.dialect.name != "mysql":
        raise SchemaMismatchError("初始化只支持已验证的 MySQL 8。")
    if connection.dialect.is_mariadb:
        raise SchemaMismatchError("当前初始化仅验证 MySQL，不适用于 MariaDB。")
    if connection.dialect.server_version_info < (8, 0, 16):
        raise SchemaMismatchError("需要 MySQL 8.0.16 或更新版本以确保 CHECK 生效。")
    if connection.engine.url.database.lower() in {"mysql", "sys", "information_schema", "performance_schema"}:
        raise SchemaMismatchError("禁止在 MySQL 系统库中初始化业务表。")
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    views = set(inspector.get_view_names())
    missing = []
    for table in Base.metadata.sorted_tables:
        if table.name in views:
            raise SchemaMismatchError(f"{table.name} 已是视图，停止初始化。")
        if table.name in tables:
            validate_existing_table(connection, inspector, table)
        else:
            missing.append(table.name)
    return missing


def initialize_database(engine: Engine, *, apply: bool = False) -> list[str]:
    """默认只预览；显式 apply 才建缺失表，从不删除或修复已有表。"""
    with engine.connect() as connection:
        if not apply:
            return plan_initialization(connection)
        # 同一开发库的本工具串行执行；锁只在当前物理连接上持有。
        lock_name = "eah_init_" + hashlib.sha256(engine.url.database.encode()).hexdigest()[:32]
        locked = connection.execute(text("SELECT GET_LOCK(:name, 5)"), {"name": lock_name}).scalar_one()
        if locked != 1:
            raise SchemaMismatchError("另一个初始化正在运行，请稍后重试。")
        try:
            missing = plan_initialization(connection)
            for name in missing:
                Base.metadata.tables[name].create(connection, checkfirst=True)
                print(f"已创建表：{name}", flush=True)
            # 建表后重新反射，确认实际结构；DDL 不能作为整体回滚。
            plan_initialization(connection)
            return missing
        finally:
            connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})
