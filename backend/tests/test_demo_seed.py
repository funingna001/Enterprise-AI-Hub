import hashlib
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy import func, insert, select, text
from sqlalchemy.orm import Session

from app.db.testing import create_test_database_engine
from app.db import seed as seed_module
from app.db.demo_data import DEMO_TABLES, DEMO_TASKS
from app.db.initialize import initialize_database
from app.db.seed import DemoSeedConflictError, fill_demo_seed, plan_demo_seed, seed_demo_data
from app.models import Department, Task


def fake_session(rows_by_table):
    session = MagicMock()
    session.new = session.dirty = session.deleted = set()
    session.get.side_effect = lambda model, key, **kwargs: SimpleNamespace(department_id=key)
    session.scalars.side_effect = [SimpleNamespace(all=lambda rows=rows: rows) for rows in rows_by_table]
    return session


def test_empty_plan_previews_every_record_without_writing() -> None:
    session = fake_session([[], [], []])
    missing = plan_demo_seed(session)
    assert {name: len(rows) for name, rows in missing.items()} == {
        "departments": 2, "employees": 2, "tasks": 3,
    }
    session.add.assert_not_called()
    session.flush.assert_not_called()
    session.commit.assert_not_called()


def test_recognized_records_are_kept_even_after_business_fields_change() -> None:
    rows = [[SimpleNamespace(organization_id=1, **record) for record in records] for _, _, records in DEMO_TABLES]
    rows[1][0].department_id = 2
    rows[2][0].status = "done"
    rows[2][0].assignee_id = None
    rows[2][0].description = "使用者更新的说明"
    session = fake_session(rows)
    counts = fill_demo_seed(session)
    assert all(count == 0 for count in counts.values())
    assert rows[1][0].department_id == 2
    assert rows[2][0].status == "done"
    assert rows[2][0].assignee_id is None
    assert rows[2][0].description == "使用者更新的说明"
    session.add.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.parametrize("table_index", [0, 1, 2])
@pytest.mark.parametrize("conflict_kind", ["occupied_id", "unexpected_demo_id"])
def test_any_ownership_conflict_stops_before_any_insert(table_index, conflict_kind) -> None:
    model, label, _ = DEMO_TABLES[table_index]
    values = {"id": 1, label: "已有真实业务记录"} if conflict_kind == "occupied_id" else {
        "id": 99, label: "[DEMO] 非清单演示记录",
    }
    rows = [[], [], []]
    rows[table_index] = [SimpleNamespace(organization_id=1, **values)]
    session = fake_session(rows)
    with pytest.raises(DemoSeedConflictError, match=model.__tablename__):
        fill_demo_seed(session)
    session.add.assert_not_called()
    session.flush.assert_not_called()


def test_partial_plan_only_adds_missing_records_in_dependency_order() -> None:
    session = fake_session([[SimpleNamespace(organization_id=1, **DEMO_TABLES[0][2][0])], [], []])
    counts = fill_demo_seed(session)
    assert counts == {"departments": 1, "employees": 2, "tasks": 3}
    added = [call.args[0] for call in session.add.call_args_list]
    assert [row.__tablename__ for row in added] == ["departments", "employees", "employees", "tasks", "tasks", "tasks"]
    assert added[0].id == 2
    assert session.flush.call_count == 3
    session.commit.assert_not_called()


def test_dirty_session_is_refused_before_queries() -> None:
    session = fake_session([])
    session.dirty = {object()}
    with pytest.raises(DemoSeedConflictError, match="会话"):
        plan_demo_seed(session)
    session.scalars.assert_not_called()


def test_seed_refuses_non_development_database() -> None:
    engine = MagicMock()
    engine.url.database = "company_production"
    with pytest.raises(DemoSeedConflictError, match="_dev"):
        seed_demo_data(engine, apply=True)
    engine.connect.assert_not_called()


def test_failed_batch_rolls_back_and_releases_same_connection_lock(monkeypatch) -> None:
    engine = MagicMock()
    engine.url.database = "unit_test_dev"
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalar_one.return_value = 1
    monkeypatch.setattr(seed_module, "plan_initialization", Mock(return_value=[]))
    session = MagicMock()
    session.new = session.dirty = session.deleted = set()
    factory = MagicMock()
    factory.return_value.__enter__.return_value = session
    monkeypatch.setattr(seed_module, "Session", factory)
    monkeypatch.setattr(seed_module, "fill_demo_seed", Mock(side_effect=RuntimeError("测试中途失败")))
    with pytest.raises(RuntimeError, match="中途失败"):
        seed_demo_data(engine, apply=True)
    assert session.begin.return_value.__exit__.call_args.args[0] is RuntimeError
    assert connection.rollback.call_count >= 2
    assert "RELEASE_LOCK" in str(connection.execute.call_args.args[0])
    factory.assert_called_once_with(bind=connection, expire_on_commit=False)


def test_cli_seed_requires_explicit_mode_before_loading_configuration(monkeypatch) -> None:
    from scripts import db as cli

    configure = Mock()
    monkeypatch.setattr(cli, "DatabaseSettings", configure)
    with pytest.raises(SystemExit) as captured:
        cli.main(["seed"])
    assert captured.value.code == 2
    configure.assert_not_called()


@pytest.mark.parametrize("mode", ["--dry-run", "--apply"])
def test_cli_seed_passes_explicit_mode_and_releases_engine(monkeypatch, mode, capsys) -> None:
    from scripts import db as cli

    engine = MagicMock()
    monkeypatch.setattr(cli, "DatabaseSettings", Mock())
    monkeypatch.setattr(cli, "create_database_engine", Mock(return_value=engine))
    fill = Mock(return_value={"mode": mode[2:], "counts": {"tasks": 3}})
    monkeypatch.setattr(cli, "seed_demo_data", fill)
    assert cli.main(["seed", mode]) == 0
    fill.assert_called_once_with(engine, apply=mode == "--apply")
    engine.dispose.assert_called_once()
    assert '"tasks": 3' in capsys.readouterr().out


@pytest.fixture
def seed_connection(test_database_settings):
    if os.environ.get("EAH_RUN_MYSQL_TESTS") != "1":
        pytest.skip("真实 MySQL 演示填充测试需显式启用")
    settings = test_database_settings
    engine = create_test_database_engine(settings)
    try:
        assert initialize_database(engine) == []
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                yield connection
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


@pytest.mark.mysql
def test_mysql_repeated_fill_is_idempotent(seed_connection) -> None:
    with Session(bind=seed_connection, join_transaction_mode="create_savepoint") as session:
        expected = {name: len(rows) for name, rows in plan_demo_seed(session).items()}
        assert fill_demo_seed(session) == expected
        counts = {model.__tablename__: session.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES}
        assert all(value == 0 for value in fill_demo_seed(session).values())
        assert {model.__tablename__: session.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES} == counts


@pytest.mark.mysql
def test_mysql_preserves_existing_task_business_values(seed_connection) -> None:
    with Session(bind=seed_connection, join_transaction_mode="create_savepoint") as session:
        fill_demo_seed(session)  # 独立空测试库先建立同一事务内的完整父子演示记录。
        task = session.get(Task, 1)
        if task is None:
            values = dict(DEMO_TASKS[0])
            values.update(status="done", assignee_id=None, description="测试已有业务修改")
            task = Task(organization_id=1, department_id=1, **values)
            session.add(task)
            session.flush()
        task.status = "done"
        task.assignee_id = None
        task.description = "测试已有业务修改"
        session.flush()
        snapshot = (task.status, task.assignee_id, task.description, task.priority, task.due_date)
        fill_demo_seed(session)
        session.expire_all()
        assert (task.status, task.assignee_id, task.description, task.priority, task.due_date) == snapshot


@pytest.mark.mysql
def test_mysql_conflict_does_not_partially_fill_other_tables(seed_connection) -> None:
    with Session(bind=seed_connection, join_transaction_mode="create_savepoint") as session:
        session.execute(insert(Department).values(id=-2147482999, organization_id=1, name="[DEMO] 冲突回滚测试"))
        before = {model.__tablename__: session.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES}
        with pytest.raises(DemoSeedConflictError):
            fill_demo_seed(session)
        assert {model.__tablename__: session.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES} == before


@pytest.mark.mysql
def test_mysql_late_failure_rolls_back_whole_batch_and_releases_lock(seed_connection, monkeypatch) -> None:
    """真实执行整批 flush 后注入故障，确认外层事务没有留下部分数据。"""
    engine = seed_connection.engine
    with engine.connect() as connection:
        before = {model.__tablename__: connection.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES}
    real_fill = seed_module.fill_demo_seed

    def fail_after_flush(session):
        real_fill(session)
        raise RuntimeError("测试整批写入后失败")

    monkeypatch.setattr(seed_module, "fill_demo_seed", fail_after_flush)
    with pytest.raises(RuntimeError, match="整批写入后失败"):
        seed_demo_data(engine, apply=True)

    lock_name = "eah_init_" + hashlib.sha256(engine.url.database.encode()).hexdigest()[:32]
    with engine.connect() as connection:
        after = {model.__tablename__: connection.scalar(select(func.count()).select_from(model)) for model, _, _ in DEMO_TABLES}
        assert after == before
        assert connection.execute(text("SELECT IS_FREE_LOCK(:name)"), {"name": lock_name}).scalar_one() == 1
