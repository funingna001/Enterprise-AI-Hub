import json
import os
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy import Connection, func, select
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from app.db.testing import create_test_database_engine
from app.db.initialize import initialize_database
from app.models import Employee, Task
from app.models.identity import INITIAL_ORGANIZATION_ID
from scripts.query_examples import TASK_STATUSES, build_query_examples


def mock_result(rows: list[dict]) -> Mock:
    result = Mock()
    result.mappings.return_value.all.return_value = rows
    return result


def mock_session(rows_by_query: list[list[dict]]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.execute.side_effect = [mock_result(rows) for rows in rows_by_query]
    return session


@pytest.fixture
def query_rows() -> list[list[dict]]:
    employees = [
        {"id": 2, "name": "测试员工", "department_id": 1, "department_name": "测试部门"}
    ]
    tasks = [
        {
            "id": 3,
            "title": "已分配任务",
            "description": "用于验证关联字段",
            "assignee_id": 2,
            "assignee_name": "测试员工",
            "department_id": 1,
            "department_name": "测试部门",
            "status": "done",
            "priority": "high",
            "due_date": date(2026, 11, 20),
            "created_at": datetime(2026, 11, 15, 8, 30),
        },
        {
            "id": 4,
            "title": "未分配任务",
            "description": None,
            "assignee_id": None,
            "assignee_name": None,
            "department_id": None,
            "department_name": None,
            "status": "todo",
            "priority": "medium",
            "due_date": None,
            "created_at": datetime(
                2026, 11, 15, 16, 30, tzinfo=timezone(timedelta(hours=8))
            ),
        },
    ]
    return [employees, tasks, [tasks[1]], [{"status": "done", "count": 1}, {"status": "todo", "count": 1}]]


def test_query_examples_convert_dates_and_keep_unassigned_tasks(query_rows) -> None:
    session = mock_session(query_rows)

    result = build_query_examples(session)

    assert result["employees"] == query_rows[0]
    assert result["tasks"][0]["assignee_name"] == "测试员工"
    assert result["tasks"][0]["department_name"] == "测试部门"
    assert result["tasks"][0]["due_date"] == "2026-11-20"
    for task in result["tasks"]:
        assert task["created_at"] == "2026-11-15T08:30:00Z"
    unassigned = result["tasks"][1]
    assert unassigned["assignee_id"] is None
    assert unassigned["assignee_name"] is None
    assert unassigned["department_id"] is None
    assert unassigned["department_name"] is None
    assert unassigned["due_date"] is None
    assert result["todo_tasks"] == [unassigned]
    assert result["status_counts"] == {"todo": 1, "in_progress": 0, "done": 1}
    assert json.loads(json.dumps(result, ensure_ascii=False)) == result
    # 转换只作用于结果副本，不改写会话返回的原始日期对象。
    assert isinstance(query_rows[1][0]["due_date"], date)
    assert isinstance(query_rows[1][0]["created_at"], datetime)


def test_queries_use_fixed_selects_joins_limits_and_bound_status(query_rows) -> None:
    session = mock_session(query_rows)

    build_query_examples(session)

    statements = [call.args[0] for call in session.execute.call_args_list]
    assert len(statements) == 4
    assert all(isinstance(statement, Select) for statement in statements)
    employee_join = statements[0].get_final_froms()[0]
    assert employee_join.isouter is False
    assert employee_join.left.name == "employees"
    assert employee_join.right.name == "departments"
    task_join = statements[1].get_final_froms()[0]
    assert task_join.isouter is True
    assert task_join.right.name == "departments"
    assert task_join.left.isouter is True
    assert task_join.left.right.name == "employees"

    for statement, table in zip(statements[:3], ["employees", "tasks", "tasks"]):
        compiled = statement.compile(dialect=mysql.dialect())
        sql = " ".join(str(compiled).replace("`", "").lower().split())
        assert "limit" in sql
        assert 20 in compiled.params.values()
        assert f"order by {table}.id" in sql
    todo_query = statements[2].compile(dialect=mysql.dialect())
    assert "todo" in todo_query.params.values()
    assert "'todo'" not in str(todo_query)
    counts_sql = " ".join(str(statements[3]).lower().split())
    assert "group by tasks.status" in counts_sql
    assert "limit" not in counts_sql
    session.no_autoflush.__enter__.assert_called_once()
    session.no_autoflush.__exit__.assert_called_once()
    for method in ["add", "add_all", "delete", "flush", "commit", "rollback"]:
        getattr(session, method).assert_not_called()


def test_empty_tables_return_empty_lists_and_zero_counts() -> None:
    result = build_query_examples(mock_session([[], [], [], []]))

    assert result == {
        "employees": [],
        "tasks": [],
        "todo_tasks": [],
        "status_counts": {"todo": 0, "in_progress": 0, "done": 0},
    }


def test_query_examples_do_not_autoflush_pending_objects(monkeypatch) -> None:
    """真实 Session 无数据库绑定；替换 execute，验证不会刷新待保存对象。"""
    with Session() as session:
        pending_task = Task(title="不应写入数据库的待保存任务")
        session.add(pending_task)

        def execute_read_only(statement):
            assert session.autoflush is False
            assert isinstance(statement, Select)
            return mock_result([])

        flush = Mock(side_effect=AssertionError("只读示例不应刷新待保存对象"))
        commit = Mock(side_effect=AssertionError("只读示例不应提交事务"))
        monkeypatch.setattr(session, "execute", execute_read_only)
        monkeypatch.setattr(session, "flush", flush)
        monkeypatch.setattr(session, "commit", commit)

        build_query_examples(session)

        assert session.autoflush is True
        assert pending_task in session.new
        assert pending_task.id is None
        flush.assert_not_called()
        commit.assert_not_called()


@pytest.fixture
def mysql_connection(test_database_settings) -> Iterator[Connection]:
    """仅预检独立测试库；只读事务结束后回滚，不建表或提交。"""
    settings = test_database_settings
    engine = create_test_database_engine(settings)
    try:
        assert initialize_database(engine, apply=False) == [], "请先执行 scripts.migrate --target test upgrade --apply"
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                yield connection
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


@pytest.mark.mysql
@pytest.mark.skipif(
    os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="真实 MySQL 测试需显式启用"
)
def test_mysql_query_examples_match_existing_rows(mysql_connection) -> None:
    with Session(bind=mysql_connection, join_transaction_mode="create_savepoint") as session:
        result = build_query_examples(session)

        json.dumps(result, ensure_ascii=False)
        for key in ["employees", "tasks", "todo_tasks"]:
            rows = result[key]
            assert len(rows) <= 20
            assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)
        for employee in result["employees"]:
            original = session.get(Employee, employee["id"])
            assert employee["department_name"] == original.department.name
        for task in result["tasks"]:
            original = session.get(Task, task["id"])
            assert task["created_at"].endswith("Z")
            if original.assignee is None:
                assert task["assignee_name"] is None
                assert task["department_name"] is None
            else:
                assert task["assignee_name"] == original.assignee.name
                assert task["department_name"] == original.assignee.department.name
        assert all(task["status"] == "todo" for task in result["todo_tasks"])
        for status in TASK_STATUSES:
            expected_count = session.scalar(
                select(func.count(Task.id)).where(Task.organization_id == INITIAL_ORGANIZATION_ID,
                                                  Task.archived_at.is_(None), Task.status == status)
            )
            assert result["status_counts"][status] == expected_count
        assert not session.new and not session.dirty and not session.deleted
