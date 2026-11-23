from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.identity import resolve_actor
from app.services.authorization import Actor
from app.db.dependencies import get_session
from app.main import create_app
from app.models import Department, Employee, Task


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr("app.services.audit.record_failure", lambda *args: None)
    session = MagicMock(spec=Session)
    session.get_transaction.return_value = None
    app = create_app()
    app.dependency_overrides[resolve_actor] = lambda: Actor(1, 1, "org_admin")
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client, session


def task_record(**overrides):
    values = dict(
        id=42, title="测试任务", description=None, assignee_id=None,
        status="todo", priority="medium", due_date=None,
        created_at=datetime(2026, 11, 16, 8, 0, 0),
    )
    values.update(overrides)
    return Task(**values)


@pytest.mark.parametrize(("url", "row", "expected"), [
    ("/departments", Department(id=3, name="研发部"), {"id": 3, "name": "研发部"}),
    ("/employees", Employee(id=4, name="员工", department_id=3),
     {"id": 4, "name": "员工", "department_id": 3}),
])
def test_list_responses_and_pagination(api, url, row, expected):
    client, session = api
    session.scalars.return_value.all.return_value = [row]
    response = client.get(url, params={"offset": 2, "limit": 5})
    assert response.status_code == 200
    assert response.json() == [expected]
    statement = session.scalars.call_args.args[0]
    assert statement.compile().params == {"organization_id_1": 1, "param_1": 5, "param_2": 2}


def test_task_list_and_detail_preserve_nulls_and_utc(api):
    client, session = api
    session.scalars.return_value.all.return_value = [task_record()]
    session.scalar.return_value = task_record()
    listing = client.get("/tasks")
    detail = client.get("/tasks/42")
    assert listing.status_code == detail.status_code == 200
    assert listing.json() == [detail.json()]
    assert detail.json()["assignee_id"] is None
    assert detail.json()["created_at"] == "2026-11-16T08:00:00Z"


@pytest.mark.parametrize("url", ["/departments", "/employees", "/tasks"])
def test_empty_lists(api, url):
    client, session = api
    session.scalars.return_value.all.return_value = []
    assert client.get(url).json() == []


@pytest.mark.parametrize("body", [{}, {"title": None}, {"title": " "}, {"priority": None},
                                  {"status": "done"}, {"assignee_id": True}, {"description": "中" * 21846}])
def test_invalid_partial_edit_before_write(api, body):
    client, session = api
    assert client.patch("/tasks/42", json=body).status_code == 422
    session.begin.assert_not_called()


@pytest.mark.parametrize("path", ["/tasks", "/tasks/stats"])
def test_invalid_date_range_before_query(api, path):
    client, session = api
    assert client.get(path, params={"due_from": "2026-11-21", "due_to": "2026-11-20"}).status_code == 422
    session.execute.assert_not_called()
    session.scalars.assert_not_called()


def test_missing_task_returns_404(api):
    client, session = api
    session.scalar.return_value = None
    response = client.get("/tasks/2147483647")
    assert response.status_code == 404
    assert response.json() == {"detail": "任务不存在"}


@pytest.mark.parametrize("url", [
    "/tasks/0", "/tasks/-1", "/tasks/abc", "/tasks/2147483648",
    "/tasks?limit=101", "/employees?offset=-1", "/departments?limit=0",
])
def test_invalid_path_and_pagination(api, url):
    client, session = api
    assert client.get(url).status_code == 422
    session.scalar.assert_not_called()
    session.scalars.assert_not_called()


@pytest.mark.parametrize("values", [
    {}, {"title": " \t\n "}, {"title": "x" * 201},
    {"title": "任务", "status": "DONE"},
    {"title": "任务", "priority": "urgent"},
    {"title": "任务", "assignee_id": 0},
    {"title": "任务", "assignee_id": True},
    {"title": "任务", "assignee_id": "1"},
    {"title": "任务", "id": 1},
    {"title": "任务", "due_date": "2026-02-30"},
    {"title": "任务", "description": "中" * 21846},
])
def test_invalid_creation_never_writes(api, values):
    client, session = api
    assert client.post("/tasks", json=values).status_code == 422
    session.add.assert_not_called()
    session.begin.assert_not_called()


@pytest.mark.parametrize(("values", "expected_status"), [
    ({"due_date": "2026-11-18"}, 422),
    ({"status": "todo", "due_date": "2026-11-18"}, 422),
    ({"status": "in_progress", "due_date": "2026-11-18"}, 422),
    ({"status": "done", "due_date": "2026-11-18"}, 201),
    ({"status": "todo", "due_date": "2026-11-19"}, 201),
    ({"status": "in_progress", "due_date": "2026-11-20"}, 201),
    ({"status": "in_progress", "due_date": None}, 201),
])
def test_creation_due_date_at_beijing_midnight(api, values, expected_status):
    client, session = api
    instant = datetime(2026, 11, 18, 16, tzinfo=timezone.utc)

    def assign_generated_fields(row):
        if isinstance(row, Task):
            row.id = 42
            row.created_at = instant

    session.add.side_effect = assign_generated_fields
    with patch("app.schemas.task.datetime") as clock:
        clock.now.side_effect = lambda tz: instant.astimezone(tz)
        response = client.post("/tasks", json={"title": "截止日期测试", **values})
    assert response.status_code == expected_status
    if expected_status == 422:
        assert response.json()["detail"][0]["loc"] == ["body", "due_date"]
        session.add.assert_not_called()
    else:
        assert response.json()["due_date"] == values["due_date"]


def test_creation_uses_defaults_and_commits_before_201(api):
    client, session = api

    def generated_fields(task):
        task.id = 42
        task.created_at = datetime(2026, 11, 16, 8)
        task.status = task.status or "todo"
        task.priority = task.priority or "medium"

    session.add.side_effect = lambda row: generated_fields(row) if isinstance(row, Task) else None
    response = client.post("/tasks", json={"title": "  新任务  "})
    assert response.status_code == 201
    assert response.headers["location"] == "/tasks/42"
    assert response.json()["title"] == "新任务"
    assert response.json()["status"] == "todo"
    assert response.json()["priority"] == "medium"
    assert response.json()["created_at"].endswith("Z")
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


def test_nonexistent_assignee_returns_422_before_insert(api):
    client, session = api
    session.scalar.return_value = None
    response = client.post("/tasks", json={"title": "任务", "assignee_id": 123})
    assert response.status_code == 422
    assert response.json() == {"detail": "负责人不存在"}
    session.add.assert_not_called()


def test_concurrent_foreign_key_conflict_returns_safe_409(api):
    client, session = api
    session.scalar.return_value = Employee(id=1, name="员工", department_id=1)
    session.flush.side_effect = IntegrityError("private SQL", {}, RuntimeError("private password"))
    response = client.post("/tasks", json={"title": "任务", "assignee_id": 1})
    assert response.status_code == 409
    assert "private" not in response.text
    assert session.begin.return_value.__exit__.call_args.args[0] is IntegrityError


def test_failed_commit_does_not_return_201(api):
    client, session = api
    session.add.side_effect = lambda row: (
        setattr(row, "id", 42), setattr(row, "created_at", datetime(2026, 11, 16, 8)),
        setattr(row, "status", "todo"), setattr(row, "priority", "medium"),
    ) if isinstance(row, Task) else None
    session.begin.return_value.__exit__.side_effect = OperationalError(
        "private SQL", {}, RuntimeError("private password")
    )
    response = client.post("/tasks", json={"title": "任务"})
    assert response.status_code == 503
    assert "private" not in response.text


def test_request_sessions_close_and_application_disposes_pool(monkeypatch):
    from app.db import dependencies

    engine = MagicMock()
    factory = MagicMock()
    session = factory.return_value.__enter__.return_value
    session.scalars.return_value.all.return_value = []
    monkeypatch.setattr(dependencies, "create_database_engine", lambda settings: engine)
    monkeypatch.setattr(dependencies, "DatabaseSettings", lambda: object())
    monkeypatch.setattr(dependencies, "create_session_factory", lambda value: factory)
    app = create_app()
    app.dependency_overrides[resolve_actor] = lambda: Actor(1, 1, "org_admin")
    with TestClient(app) as client:
        assert client.get("/tasks").status_code == 200
        assert client.get("/departments").status_code == 200
        assert factory.call_count == 2
        assert factory.return_value.__exit__.call_count == 2
        engine.dispose.assert_not_called()
    engine.dispose.assert_called_once()


def test_database_error_is_redacted(api):
    client, session = api
    session.scalars.side_effect = OperationalError("private SQL", {}, RuntimeError("private password"))
    response = client.get("/tasks")
    assert response.status_code == 503
    assert response.json() == {"detail": "数据库暂不可用"}


def test_health_and_openapi_work_without_database_config(monkeypatch):
    from app.core.config import DatabaseSettings

    monkeypatch.setitem(DatabaseSettings.model_config, "env_file", None)
    import os
    for name in tuple(os.environ):
        if name.upper().startswith("DB_"):
            monkeypatch.delenv(name)
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        schema = client.get("/openapi.json").json()
        assert set(schema["paths"]) == {
            "/health", "/ready", "/departments", "/employees", "/tasks", "/tasks/{id}",
            "/tasks/{id}/status", "/tasks/{id}/assignee", "/tasks/stats",
            "/tasks/{id}/archive", "/tasks/{id}/comments", "/tasks/{id}/history",
            "/departments/{id}", "/employees/{id}", "/auth/login", "/auth/logout", "/auth/me",
            "/accounts", "/accounts/{id}", "/audit-logs",
            "/agent/proposals", "/agent/proposals/{id}", "/agent/proposals/{id}/{action}",
            "/agent/runs", "/agent/runs/{id}", "/agent/runs/{id}/cancel", "/rag/questions", "/tasks/{id}/documents", "/tasks/{id}/documents/{document_id}",
            "/documents/{id}/versions/{number}/chunks/{ordinal}",
            "/documents", "/documents/{id}", "/documents/{id}/versions",
            "/documents/{id}/versions/{number}/download", "/documents/{id}/versions/{number}/retry",
        }
        assert "patch" in schema["paths"]["/tasks/{id}/status"]
        filters = {"status", "assignee_id", "unassigned", "keyword", "due_from", "due_to", "archived", "overdue"}
        assert {item["name"] for item in schema["paths"]["/tasks"]["get"]["parameters"]} == filters | {"offset", "limit"}
        for route in ("/tasks/{id}", "/tasks/{id}/archive"):
            assert {"id", "X-CSRF-Token"} <= {p["name"] for p in schema["paths"][route]["patch"]["parameters"]}
        stats_api = schema["paths"]["/tasks/stats"]["get"]
        assert {item["name"] for item in stats_api["parameters"]} == filters
        assert {"200", "422", "500", "503"} <= stats_api["responses"].keys()
        assert set(schema["components"]["schemas"]["TaskStats"]["properties"]) == {
            "total", "todo", "in_progress", "done",
        }
        assert client.get("/tasks").status_code == 401
        assert client.get("/tasks", headers={"Cookie": "eah_session=" + "a" * 43}).status_code == 503
        assert client.get("/tasks/stats").status_code == 401
        assert app.state.database.engine is None


@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_json_write_preflight(method):
    with TestClient(create_app()) as client:
        response = client.options("/tasks", headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type",
        })
        assert response.status_code == 200
        assert method in response.headers["access-control-allow-methods"]
        assert "content-type" in response.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("status", ["todo", "in_progress", "done"])
def test_patch_status_preserves_other_fields_and_commits(api, status):
    client, session = api
    task = task_record(description="保持原说明", assignee_id=7, priority="high", due_date=date(2020, 1, 1))
    session.scalar.return_value = task
    before = client.get("/tasks/42").json()
    session.scalar.reset_mock()
    response = client.patch("/tasks/42/status", json={"status": status})
    assert response.status_code == 200
    updated_at = response.json()["updated_at"]
    assert bool(updated_at) == (status != before["status"])
    assert response.json() == {**before, "status": status, "updated_at": updated_at}
    session.scalar.assert_called_once()
    assert "FOR UPDATE" in str(session.scalar.call_args.args[0])
    assert session.scalar.call_args.args[0].compile().params == {"id_1": 42, "organization_id_1": 1}
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


def test_patch_missing_task_returns_404_without_updating(api):
    client, session = api
    session.scalar.return_value = None
    response = client.patch("/tasks/2147483647/status", json={"status": "done"})
    assert response.status_code == 404
    assert response.json() == {"detail": "任务不存在"}
    session.flush.assert_not_called()
    assert session.begin.return_value.__exit__.call_args.args[0].__name__ == "TaskNotFoundError"


@pytest.mark.parametrize("values", [
    {}, {"status": None}, {"status": "blocked"}, {"status": "DONE"},
    {"status": " done "}, {"status": 1}, {"status": True},
    {"status": "done", "title": "越权修改标题"},
])
def test_invalid_status_body_never_enters_update_service(api, values):
    client, session = api
    response = client.patch("/tasks/42/status", json=values)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    session.begin.assert_not_called()
    session.scalar.assert_not_called()
    session.flush.assert_not_called()


@pytest.mark.parametrize("task_id", ["0", "-1", "abc", "2147483648"])
def test_invalid_patch_id_never_queries(api, task_id):
    client, session = api
    assert client.patch(f"/tasks/{task_id}/status", json={"status": "done"}).status_code == 422
    session.begin.assert_not_called()


@pytest.mark.parametrize("phase", ["flush", "commit"])
def test_failed_status_update_returns_error_instead_of_200(api, phase):
    client, session = api
    session.scalar.return_value = task_record()
    error = OperationalError("private SQL", {}, RuntimeError("private password"))
    if phase == "flush":
        session.flush.side_effect = error
    else:
        session.begin.return_value.__exit__.side_effect = error
    response = client.patch("/tasks/42/status", json={"status": "done"})
    assert response.status_code == 503
    assert response.json() == {"detail": "数据库暂不可用"}
    assert "private" not in response.text


def test_status_integrity_conflict_is_redacted(api):
    client, session = api
    session.scalar.return_value = task_record()
    session.flush.side_effect = IntegrityError("private SQL", {}, RuntimeError("private password"))
    response = client.patch("/tasks/42/status", json={"status": "done"})
    assert response.status_code == 409
    assert response.json() == {"detail": "任务状态更新发生数据冲突，请重试"}
    assert "private" not in response.text


@pytest.mark.parametrize("query", [
    "status=blocked", "status=DONE", "status=", "assignee_id=0", "assignee_id=-1",
    "assignee_id=abc", "assignee_id=true", "assignee_id=null", "assignee_id=2147483648",
])
def test_invalid_task_filters_never_query(api, query):
    client, session = api
    response = client.get("/tasks?" + query)
    assert response.status_code == 422
    session.scalars.assert_not_called()


@pytest.mark.parametrize(("rows", "expected"), [
    ([], {"total": 0, "todo": 0, "in_progress": 0, "done": 0}),
    ([("todo", 3), ("done", 2)], {"total": 5, "todo": 3, "in_progress": 0, "done": 2}),
    ([("todo", 21), ("in_progress", 2), ("done", 7)],
     {"total": 30, "todo": 21, "in_progress": 2, "done": 7}),
])
def test_task_stats_route_and_zero_filled_counts(api, rows, expected):
    client, session = api
    session.execute.return_value.all.return_value = rows
    response = client.get("/tasks/stats")
    assert response.status_code == 200
    assert response.json() == expected
    session.scalar.assert_not_called()  # /stats 不能进入 /{id} 路由。


@pytest.mark.parametrize("filters", [
    {}, {"status": "todo"}, {"assignee_id": 7}, {"status": "done", "assignee_id": 7},
])
def test_stats_query_filters_without_pagination(api, filters):
    client, session = api
    session.execute.return_value.all.return_value = []
    response = client.get("/tasks/stats", params={**filters, "offset": 100, "limit": 1})
    assert response.status_code == 200
    statement = session.execute.call_args.args[0]
    compiled = statement.compile()
    assert sorted(compiled.params.values(), key=str) == sorted([1, *filters.values()], key=str)
    assert "LIMIT" not in str(compiled) and "OFFSET" not in str(compiled)
    if len(filters) == 2:
        assert " AND " in str(compiled)


@pytest.mark.parametrize("query", [
    "status=blocked", "status=DONE", "status=", "assignee_id=0", "assignee_id=-1",
    "assignee_id=abc", "assignee_id=true", "assignee_id=null", "assignee_id=2147483648",
])
def test_invalid_stats_filters_never_query(api, query):
    client, session = api
    assert client.get("/tasks/stats?" + query).status_code == 422
    session.execute.assert_not_called()


@pytest.mark.parametrize(("error_type", "status", "detail"), [
    (OperationalError, 503, "数据库暂不可用"), (SQLAlchemyError, 500, "数据库操作失败"),
])
def test_stats_database_failure_is_redacted(api, error_type, status, detail):
    client, session = api
    session.execute.side_effect = (
        error_type("private SQL", {}, RuntimeError("private password"))
        if error_type is OperationalError else error_type("private driver detail")
    )
    response = client.get("/tasks/stats")
    assert response.status_code == status
    assert response.json() == {"detail": detail}
    assert "private" not in response.text


@pytest.mark.parametrize('body', [{}, {'assignee_id': True}, {'assignee_id': '1'}, {'assignee_id': 0}, {'assignee_id': -1}, {'assignee_id': 2147483648}, {'assignee_id': 1, 'status': 'done'}])
def test_invalid_assignee_update_never_writes(api, body):
    client, session = api
    assert client.patch('/tasks/42/assignee', json=body).status_code == 422
    session.begin.assert_not_called()


@pytest.mark.parametrize('assignee_id', [None, 7])
def test_update_assignee_preserves_other_fields(api, assignee_id):
    client, session = api
    task = task_record(assignee_id=3, status='done', description='保留描述')
    session.scalar.side_effect = lambda stmt: task if stmt.column_descriptions[0]['entity'] is Task else Employee(id=7, name='员工', department_id=1)
    before = client.get('/tasks/42').json()
    response = client.patch('/tasks/42/assignee', json={'assignee_id': assignee_id})
    assert response.status_code == 200
    assert response.json()['updated_at'].endswith('Z')
    assert response.json() == {**before, 'assignee_id': assignee_id, 'department_id': 1 if assignee_id else None,
                               'updated_at': response.json()['updated_at']}
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


def test_assignee_update_missing_resources(api):
    client, session = api
    session.scalar.return_value = None
    assert client.patch('/tasks/42/assignee', json={'assignee_id': 7}).status_code == 404
    session.scalar.side_effect = lambda stmt: task_record() if stmt.column_descriptions[0]['entity'] is Task else None
    assert client.patch('/tasks/42/assignee', json={'assignee_id': 7}).status_code == 422
    session.flush.assert_not_called()


@pytest.mark.parametrize('phase', ['flush', 'commit', 'constraint'])
def test_assignee_write_failure_not_reported_as_success(api, phase):
    client, session = api
    session.scalar.return_value = task_record()
    error = IntegrityError('private SQL', {}, RuntimeError('private')) if phase == 'constraint' else OperationalError('private SQL', {}, RuntimeError('private'))
    if phase == 'commit':
        session.begin.return_value.__exit__.side_effect = error
    else:
        session.flush.side_effect = error
    response = client.patch('/tasks/42/assignee', json={'assignee_id': None})
    assert response.status_code == (409 if phase == 'constraint' else 503)
    assert 'private' not in response.text


@pytest.mark.parametrize('route', ['/tasks', '/tasks/stats'])
def test_unassigned_filter_rejects_conflicting_or_invalid_query(api, route):
    client, session = api
    assert client.get(route, params={'unassigned': 'true', 'assignee_id': 7}).status_code == 422
    assert client.get(route, params={'unassigned': 'invalid'}).status_code == 422
    session.execute.assert_not_called()
    session.scalars.assert_not_called()


def test_unassigned_uses_same_null_condition_for_list_and_stats(api):
    client, session = api
    session.scalars.return_value.all.return_value = []
    session.execute.return_value.all.return_value = []
    assert client.get('/tasks?unassigned=true&status=todo').json() == []
    assert client.get('/tasks/stats?unassigned=true&status=todo').json()['total'] == 0
    for call in [session.scalars.call_args, session.execute.call_args]:
        assert 'tasks.assignee_id IS NULL' in str(call.args[0].compile())
