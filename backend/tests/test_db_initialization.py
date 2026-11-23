from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy import Table, URL
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import configure_mappers

from app.db import initialize as initialization
from app.db.base import Base
from app.db.initialize import SchemaMismatchError, initialize_database, normalize_sql
from app.models import Department, Employee, Task


def test_models_link_objects_without_database_connection() -> None:
    configure_mappers()
    department = Department(name="测试部门")
    employee = Employee(name="测试员工", department=department)
    assert employee in department.employees
    assert Task.__table__.c.assignee_id.nullable is True
    assert Employee.__table__.c.department_id.nullable is False


def test_mysql_ddl_has_constraints_defaults_and_no_cascade_delete() -> None:
    from sqlalchemy.schema import CreateTable

    ddl = str(CreateTable(Task.__table__).compile(dialect=mysql.dialect()))
    assert "UTC_TIMESTAMP(6)" in ddl
    assert "FOREIGN KEY(organization_id, assignee_id)" in ddl
    assert "in_progress" in ddl
    assert "utf8mb4_bin" in ddl
    table_names = [table.name for table in Base.metadata.sorted_tables]
    assert table_names.index("organizations") < table_names.index("tasks")
    assert "ON DELETE RESTRICT" in str(
        CreateTable(Employee.__table__).compile(dialect=mysql.dialect())
    )


def test_comparison_preserves_case_and_spaces_inside_literals() -> None:
    assert normalize_sql("(`status` in (_utf8mb4'todo'))") == normalize_sql("status IN ('todo')")
    assert normalize_sql("status IN ('TODO')") != normalize_sql("status IN ('todo')")
    assert normalize_sql("'in progress'") != normalize_sql("'inprogress'")


@pytest.fixture
def environment(monkeypatch):
    """使用反射替身测试安全分支，绝不连接数据库。"""
    connection = MagicMock()
    connection.dialect = mysql.dialect()
    connection.dialect.server_version_info = (8, 0, 41)
    connection.engine.url = URL.create("mysql+pymysql", database="unit_test")
    inspector = MagicMock()
    inspector.get_table_names.return_value = []
    inspector.get_view_names.return_value = []
    monkeypatch.setattr(initialization, "inspect", Mock(return_value=inspector))
    return connection, inspector


def test_preview_returns_missing_tables_without_creating(environment, monkeypatch) -> None:
    connection, _ = environment
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    create = Mock()
    monkeypatch.setattr(Table, "create", create)
    assert initialize_database(engine) == [table.name for table in Base.metadata.sorted_tables]
    create.assert_not_called()
    connection.execute.assert_not_called()


def test_all_existing_objects_are_checked_before_any_create(environment, monkeypatch) -> None:
    connection, inspector = environment
    inspector.get_table_names.return_value = ["employees"]
    inspector.get_columns.return_value = []
    engine = MagicMock()
    engine.url = connection.engine.url
    engine.connect.return_value.__enter__.return_value = connection
    connection.execute.return_value.scalar_one.return_value = 1
    create = Mock()
    monkeypatch.setattr(Table, "create", create)
    with pytest.raises(SchemaMismatchError, match="字段集合"):
        initialize_database(engine)
    create.assert_not_called()
    connection.execute.assert_not_called()


@pytest.mark.parametrize("reason", ["view", "system", "old_version"])
def test_precheck_refuses_unsafe_targets(environment, reason) -> None:
    connection, inspector = environment
    if reason == "view":
        inspector.get_view_names.return_value = ["tasks"]
    elif reason == "system":
        connection.engine.url = URL.create("mysql+pymysql", database="mysql")
    else:
        connection.dialect.server_version_info = (8, 0, 15)
    with pytest.raises(SchemaMismatchError):
        initialization.plan_initialization(connection)


def test_legacy_initializer_apply_is_rejected_without_connecting(environment, monkeypatch) -> None:
    connection, _ = environment
    engine = MagicMock()
    engine.url = connection.engine.url
    engine.connect.return_value.__enter__.return_value = connection
    connection.execute.return_value.scalar_one.return_value = 0
    create = Mock()
    monkeypatch.setattr(Table, "create", create)
    with pytest.raises(SchemaMismatchError, match="迁移工具"):
        initialize_database(engine, apply=True)
    create.assert_not_called()
    engine.connect.assert_not_called()


def test_mysql_reflected_collation_is_compatible_but_different_collation_is_not(environment) -> None:
    """回归真实 MySQL 对继承排序规则的反射差异，不放宽真实字符集检查。"""
    connection, inspector = environment
    inspector.get_table_names.return_value = ["departments"]
    inspector.get_columns.return_value = [
        {"name": "id", "type": mysql.INTEGER(), "nullable": False, "default": None, "autoincrement": True},
        {"name": "name", "type": mysql.VARCHAR(100, collation="utf8mb4_unicode_ci"), "nullable": False, "default": None},
    ]
    inspector.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
    inspector.get_foreign_keys.return_value = []
    inspector.get_indexes.return_value = [{"column_names": ["name"], "unique": True}]
    inspector.get_unique_constraints.return_value = [{"column_names": ["name"]}]
    inspector.get_check_constraints.return_value = [{"name": "ck_departments_name", "sqltext": "(char_length(trim(`name`)) > 0)"}]
    inspector.get_table_options.return_value = {"mysql_engine": "InnoDB", "mysql_default charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}
    connection.execute.return_value.scalars.return_value.all.return_value = ["YES"]
    from app.db.baseline import baseline_metadata
    assert initialization.plan_initialization(connection, metadata=baseline_metadata()) == ["employees", "tasks"]
    inspector.get_columns.return_value[1]["type"] = mysql.VARCHAR(100, collation="utf8mb4_bin")
    with pytest.raises(SchemaMismatchError, match="类型或可空性"):
        initialization.plan_initialization(connection, metadata=baseline_metadata())
