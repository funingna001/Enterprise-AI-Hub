from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy import URL

from app.db import migrations
from app.db.baseline import BASELINE_REVISION, baseline_metadata
from app.db.migrations import MigrationSafetyError, preview_sql, run_migration
from app.db.base import Base
from app import models


def test_frozen_baseline_excludes_later_organization_fields():
    frozen = baseline_metadata()
    assert frozen is not Base.metadata
    assert set(frozen.tables) == {"departments", "employees", "tasks"}
    for name in frozen.tables:
        assert set(Base.metadata.tables[name].columns.keys()) - set(frozen.tables[name].columns.keys()) == (
            {"organization_id", "department_id", "updated_at", "archived_at"} if name == "tasks" else {"organization_id"}
        )


def test_offline_sql_has_constraints_and_version_but_no_credentials():
    output = StringIO()
    preview_sql(output_buffer=output)
    sql = output.getvalue()
    for value in ("CREATE TABLE organizations", "CREATE TABLE user_accounts", "CREATE TABLE departments", "CREATE TABLE employees", "CREATE TABLE tasks", "ON DELETE RESTRICT", "ON DELETE SET NULL", "UTC_TIMESTAMP(6)", "alembic_version"):
        assert value in sql
    assert "CREATE TABLE task_comments" in sql and "CREATE TABLE task_history" in sql
    assert "pymysql://" not in sql


@pytest.fixture
def environment(monkeypatch):
    engine = MagicMock()
    engine.url = URL.create("mysql+pymysql", database="isolated_test")
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.side_effect = lambda stmt, *args: SimpleNamespace(scalar_one=lambda: "isolated_test" if "DATABASE()" in str(stmt) else 1)
    state = {"tables": ["departments", "employees", "tasks"], "missing": [], "current": [], "head": BASELINE_REVISION}
    monkeypatch.setattr(migrations, "inspect_target", lambda *args: dict(state))
    stamp = Mock()
    upgrade = Mock()
    monkeypatch.setattr(migrations.command, "stamp", stamp)
    monkeypatch.setattr(migrations.command, "upgrade", upgrade)
    return engine, connection, state, stamp, upgrade


def test_unversioned_existing_tables_cannot_be_upgraded_blindly(environment):
    engine, _, _, stamp, upgrade = environment
    with pytest.raises(MigrationSafetyError, match="基线"):
        run_migration(engine, "upgrade", target="test", apply=True)
    stamp.assert_not_called()
    upgrade.assert_not_called()


def test_partial_schema_cannot_be_stamped(environment):
    engine, _, state, stamp, _ = environment
    state["missing"] = ["employees"]
    with pytest.raises(MigrationSafetyError, match="不完整"):
        run_migration(engine, "baseline", target="test", apply=True)
    stamp.assert_not_called()


def test_compatible_existing_tables_can_be_stamped_after_checks(environment):
    engine, connection, _, stamp, _ = environment
    run_migration(engine, "baseline", target="test", apply=True)
    assert stamp.call_args.args[1] == BASELINE_REVISION
    assert "RELEASE_LOCK" in str(connection.execute.call_args.args[0])


def test_sql_failure_releases_lock_without_claiming_success(environment):
    engine, connection, _, stamp, _ = environment
    stamp.side_effect = RuntimeError("injected failure")
    with pytest.raises(RuntimeError):
        run_migration(engine, "baseline", target="test", apply=True)
    assert "RELEASE_LOCK" in str(connection.execute.call_args.args[0])


def test_status_never_mutates(environment):
    engine, connection, _, stamp, upgrade = environment
    run_migration(engine, "status", target="test")
    stamp.assert_not_called()
    upgrade.assert_not_called()
    connection.commit.assert_not_called()


@pytest.mark.parametrize("operation", ["baseline", "upgrade", "downgrade"])
def test_mutation_requires_explicit_apply(environment, operation):
    engine, *_ = environment
    with pytest.raises(MigrationSafetyError, match="apply"):
        run_migration(engine, operation, target="test")
    engine.connect.assert_not_called()


@pytest.mark.parametrize("target,revision", [("test", "base"), ("test", "-1"), ("dev", BASELINE_REVISION)])
def test_destructive_baseline_or_development_downgrade_rejected(environment, target, revision):
    engine, *_ = environment
    if target == "dev":
        engine.url = URL.create("mysql+pymysql", database="company_dev")
    with pytest.raises(MigrationSafetyError):
        run_migration(engine, "downgrade", target=target, revision=revision, apply=True)
    engine.connect.assert_not_called()


def test_busy_migration_never_stamps_or_upgrades(environment):
    engine, connection, _, stamp, upgrade = environment
    connection.execute.side_effect = lambda stmt, *args: SimpleNamespace(scalar_one=lambda: "isolated_test" if "DATABASE()" in str(stmt) else 0)
    with pytest.raises(MigrationSafetyError, match="正在运行"):
        run_migration(engine, "baseline", target="test", apply=True)
    stamp.assert_not_called()
    upgrade.assert_not_called()


@pytest.mark.parametrize("operation", ["baseline", "upgrade", "downgrade"])
def test_cli_mutations_without_apply_never_load_credentials(monkeypatch, operation):
    from scripts import migrate
    configure = Mock(side_effect=AssertionError("must not load credentials"))
    monkeypatch.setattr(migrate, "DatabaseSettings", configure)
    monkeypatch.setattr(migrate, "get_test_database_settings", configure)
    assert migrate.main(["--target", "test", operation]) == 3
    configure.assert_not_called()


@pytest.mark.parametrize("operation", ["history", "sql"])
def test_history_and_sql_preview_work_without_credentials(monkeypatch, operation, capsys):
    from scripts import migrate
    configure = Mock(side_effect=AssertionError("must not load credentials"))
    monkeypatch.setattr(migrate, "DatabaseSettings", configure)
    monkeypatch.setattr(migrate, "get_test_database_settings", configure)
    assert migrate.main(["--target", "test", operation]) == 0
    configure.assert_not_called()
    assert "0001_business" in capsys.readouterr().out


def test_unknown_database_revision_is_not_silently_stamped(monkeypatch):
    from alembic.util.exc import CommandError
    monkeypatch.setattr(migrations, "plan_initialization", lambda *args, **kwargs: [])
    monkeypatch.setattr(migrations, "inspect", lambda connection: SimpleNamespace(get_table_names=lambda: ["departments", "employees", "tasks", "alembic_version"]))
    monkeypatch.setattr(migrations.MigrationContext, "configure", lambda connection: SimpleNamespace(get_current_heads=lambda: ("unknown_revision",)))
    with pytest.raises(CommandError):
        migrations.inspect_target(MagicMock(), migrations.migration_config())


def test_container_schema_grants_match_only_the_target_database():
    connection = MagicMock()
    connection.engine.url.database = "eah_ci_test"
    rows = connection.exec_driver_sql.return_value.scalars
    rows.return_value = [r"GRANT ALL PRIVILEGES ON `eah\_ci\_test`.* TO 'runner'@'%'"]
    migrations.check_table_grants(connection, {"tasks": {"CREATE", "ALTER"}})
    connection.engine.url.database = "eahXciXtest"
    with pytest.raises(MigrationSafetyError, match="tasks:CREATE"):
        migrations.check_table_grants(connection, {"tasks": {"CREATE"}})


@pytest.mark.parametrize("code,expected", [(1045, "TEST_DB_PASSWORD"), (1049, "TEST_DB_NAME"), (1143, "权限不足")])
def test_cli_mysql_failures_are_actionable_and_hide_credentials(monkeypatch, capsys, code, expected):
    from scripts import migrate
    from sqlalchemy.exc import OperationalError
    from pymysql.err import OperationalError as DriverError
    monkeypatch.setattr(migrate, "get_test_database_settings", lambda: object())
    monkeypatch.setattr(migrate, "create_test_database_engine", Mock(side_effect=OperationalError("private SQL", {}, DriverError(code, "private-password"))))
    assert migrate.main(["--target", "test", "status"]) == 1
    output = capsys.readouterr().err
    assert expected in output
    assert "private-password" not in output and "private SQL" not in output
