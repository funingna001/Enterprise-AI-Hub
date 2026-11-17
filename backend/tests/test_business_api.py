from datetime import datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.db.dependencies import get_session
from app.main import create_app
from app.models import Department, Employee, Task


@pytest.fixture
def api():
    session = MagicMock(spec=Session)
    app = create_app()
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
    assert statement.compile().params == {"param_1": 5, "param_2": 2}


def test_task_list_and_detail_preserve_nulls_and_utc(api):
    client, session = api
    session.scalars.return_value.all.return_value = [task_record()]
    session.get.return_value = task_record()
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


def test_missing_task_returns_404(api):
    client, session = api
    session.get.return_value = None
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
    session.get.assert_not_called()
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


def test_creation_uses_defaults_and_commits_before_201(api):
    client, session = api

    def generated_fields(task):
        task.id = 42
        task.created_at = datetime(2026, 11, 16, 8)

    session.refresh.side_effect = generated_fields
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
    session.get.return_value = None
    response = client.post("/tasks", json={"title": "任务", "assignee_id": 123})
    assert response.status_code == 422
    assert response.json() == {"detail": "负责人不存在"}
    session.add.assert_not_called()


def test_concurrent_foreign_key_conflict_returns_safe_409(api):
    client, session = api
    session.get.return_value = Employee(id=1, name="员工", department_id=1)
    session.flush.side_effect = IntegrityError("private SQL", {}, RuntimeError("private password"))
    response = client.post("/tasks", json={"title": "任务", "assignee_id": 1})
    assert response.status_code == 409
    assert "private" not in response.text
    assert session.begin.return_value.__exit__.call_args.args[0] is IntegrityError


def test_failed_commit_does_not_return_201(api):
    client, session = api
    session.refresh.side_effect = lambda task: (
        setattr(task, "id", 42), setattr(task, "created_at", datetime(2026, 11, 16, 8))
    )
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
            "/health", "/departments", "/employees", "/tasks", "/tasks/{id}",
            "/tasks/{id}/status",
        }
        assert "patch" in schema["paths"]["/tasks/{id}/status"]
        assert {item["name"] for item in schema["paths"]["/tasks"]["get"]["parameters"]} == {
            "offset", "limit", "status", "assignee_id",
        }
        assert client.get("/tasks").status_code == 503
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
    task = task_record(description="保持原说明", assignee_id=7, priority="high")
    session.get.return_value = task
    before = client.get("/tasks/42").json()
    session.get.reset_mock()
    response = client.patch("/tasks/42/status", json={"status": status})
    assert response.status_code == 200
    assert response.json() == {**before, "status": status}
    session.get.assert_called_once_with(Task, 42, with_for_update=True)
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


def test_patch_missing_task_returns_404_without_updating(api):
    client, session = api
    session.get.return_value = None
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
    session.get.assert_not_called()
    session.flush.assert_not_called()


@pytest.mark.parametrize("task_id", ["0", "-1", "abc", "2147483648"])
def test_invalid_patch_id_never_queries(api, task_id):
    client, session = api
    assert client.patch(f"/tasks/{task_id}/status", json={"status": "done"}).status_code == 422
    session.begin.assert_not_called()


@pytest.mark.parametrize("phase", ["flush", "commit"])
def test_failed_status_update_returns_error_instead_of_200(api, phase):
    client, session = api
    session.get.return_value = task_record()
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
    session.get.return_value = task_record()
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
