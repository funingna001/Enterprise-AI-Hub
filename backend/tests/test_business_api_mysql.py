import os
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.identity import resolve_actor
from app.services.authorization import Actor
from app.db.testing import create_test_database_engine
from app.db.dependencies import get_session
from app.db.initialize import initialize_database
from app.main import create_app
from app.models import Department, Employee, Organization, Task, UserAccount
from app.schemas.task import BEIJING_TIME


pytestmark = [
    pytest.mark.mysql,
    pytest.mark.skipif(os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="真实 MySQL 测试需显式启用"),
]


@pytest.fixture
def api_mysql(test_database_settings):
    settings = test_database_settings
    engine = create_test_database_engine(settings)
    title = "[接口测试回滚]" + uuid4().hex
    try:
        assert initialize_database(engine) == [], "请先执行 scripts.migrate --target test upgrade --apply"
        with engine.connect() as connection:
            transaction = connection.begin()
            # 真实 commit 只释放保存点，测试结束后外层事务整体回滚。
            def override_session():
                with Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
                    yield session

            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                with session.begin():
                    organization = Organization(slug=uuid4().hex, name=title)
                    session.add(organization)
                    session.flush()
                    owner = UserAccount(organization_id=organization.id, username=uuid4().hex,
                                        role="org_admin", active=True, password_hash="unused-fixture")
                    department = Department(name=title, organization_id=organization.id)
                    session.add_all([owner, department])
                    employee = Employee(name=title, department=department)
                    session.add(employee)
                    session.flush()
                    employee_id = employee.id
                    department_id = department.id
                    actor = Actor(owner.id, organization.id, "org_admin")
            app = create_app()
            app.dependency_overrides[resolve_actor] = lambda: actor
            app.dependency_overrides[get_session] = override_session
            try:
                with TestClient(app) as client:
                    yield client, title, employee_id, department_id
            finally:
                transaction.rollback()
        # 使用新连接验证 service 的 commit 没有把测试任务持久化。
        with engine.connect() as connection:
            assert connection.scalar(select(func.count()).select_from(Task).where(Task.title == title)) == 0
            assert connection.scalar(select(func.count()).select_from(Employee).where(Employee.name == title)) == 0
            assert connection.scalar(select(func.count()).select_from(Department).where(Department.name == title)) == 0
    finally:
        engine.dispose()


def test_mysql_create_and_read_task(api_mysql):
    client, title, employee_id, _ = api_mysql
    due_date = (datetime.now(BEIJING_TIME).date() + timedelta(days=1)).isoformat()
    response = client.post("/tasks", json={
        "title": title, "description": "真实 MySQL 接口验证",
        "assignee_id": employee_id, "status": "in_progress", "priority": "high",
        "due_date": due_date,
    })
    assert response.status_code == 201
    created = response.json()
    assert created["assignee_id"] == employee_id
    assert created["created_at"].endswith("Z")
    assert created["due_date"] == due_date
    assert client.get(response.headers["location"]).json() == created
    # 创建后通过分页列表读取同一条真实记录。
    offset = 0
    while True:
        listing = client.get("/tasks", params={"offset": offset, "limit": 100})
        assert listing.status_code == 200
        rows = listing.json()
        if any(row == created for row in rows):
            break
        assert len(rows) == 100, "新创建任务应出现在列表中"
        offset += 100


def test_mysql_lists_match_existing_records(api_mysql):
    client, _, employee_id, department_id = api_mysql
    # 新建测试父记录 ID 可能超过前 100 项，分页遍历查找。
    for path, expected_id in (("departments", department_id), ("employees", employee_id)):
        offset = 0
        found = False
        while True:
            response = client.get(f"/{path}", params={"offset": offset, "limit": 100})
            assert response.status_code == 200
            rows = response.json()
            assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)
            found |= any(row["id"] == expected_id for row in rows)
            if len(rows) < 100:
                break
            offset += 100
        assert found
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_mysql_unassigned_defaults_and_invalid_creation(api_mysql):
    client, title, _, _ = api_mysql
    response = client.post("/tasks", json={"title": title})
    assert response.status_code == 201
    assert response.json()["assignee_id"] is None
    assert response.json()["status"] == "todo"
    assert response.json()["priority"] == "medium"
    for body in (
        {"title": "  "}, {"title": title, "status": "blocked"},
        {"title": title, "priority": "urgent"},
        {"title": title, "assignee_id": 2147483647},
    ):
        assert client.post("/tasks", json=body).status_code == 422
    assert client.get("/tasks/2147483647").status_code == 404


def create_test_task(client, title, **values):
    response = client.post("/tasks", json={"title": title, **values})
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize("status", ["todo", "in_progress", "done"])
def test_mysql_patch_status_and_repeated_request(api_mysql, status):
    client, title, employee_id, _ = api_mysql
    before = create_test_task(
        client, title, assignee_id=employee_id, priority="high", description="只修改状态",
        status="done", due_date="2020-01-01",
    )
    path = f"/tasks/{before['id']}/status"
    response = client.patch(path, json={"status": status})
    assert response.status_code == 200
    updated_at = response.json()["updated_at"]
    assert bool(updated_at) == (status != before["status"])
    expected = {**before, "status": status, "updated_at": updated_at}
    assert response.json() == expected
    assert client.get(f"/tasks/{before['id']}").json() == expected
    repeated = client.patch(path, json={"status": status})
    assert repeated.status_code == 200
    assert repeated.json() == expected


def test_mysql_patch_missing_and_invalid_request_leave_task_unchanged(api_mysql):
    client, title, _, _ = api_mysql
    before = create_test_task(client, title)
    for body in ({}, {"status": None}, {"status": "blocked"}, {"status": "done", "title": "修改标题"}):
        assert client.patch(f"/tasks/{before['id']}/status", json=body).status_code == 422
        assert client.get(f"/tasks/{before['id']}").json() == before
    missing = client.patch("/tasks/2147483647/status", json={"status": "done"})
    assert missing.status_code == 404
    assert missing.json() == {"detail": "任务不存在"}


def test_mysql_task_filters_and_pagination(api_mysql):
    client, title, employee_id, _ = api_mysql
    records = [
        create_test_task(client, title, assignee_id=employee_id, status="todo"),
        create_test_task(client, title, assignee_id=employee_id, status="in_progress"),
        create_test_task(client, title, assignee_id=employee_id, status="done"),
        create_test_task(client, title, assignee_id=employee_id, status="todo"),
    ]
    unassigned = create_test_task(client, title)
    filtered = client.get("/tasks", params={"assignee_id": employee_id})
    assert filtered.status_code == 200
    assert filtered.json() == records
    for status in ("todo", "in_progress", "done"):
        response = client.get("/tasks", params={"status": status, "assignee_id": employee_id})
        assert response.status_code == 200
        assert response.json() == [record for record in records if record["status"] == status]
    page = client.get("/tasks", params={"status": "todo", "assignee_id": employee_id, "offset": 1, "limit": 1})
    assert page.status_code == 200
    assert page.json() == [records[3]]
    empty = client.get("/tasks", params={"assignee_id": 2147483647})
    assert empty.status_code == 200
    assert empty.json() == []
    assert unassigned not in filtered.json()

    # 单独按状态筛选可能包含已有业务数据，读取全部分页并核对结果，不修改它们。
    rows = []
    offset = 0
    while True:
        response = client.get("/tasks", params={"status": "todo", "offset": offset})
        assert response.status_code == 200
        page_rows = response.json()
        assert all(row["status"] == "todo" for row in page_rows)
        rows.extend(page_rows)
        if len(page_rows) < 100:
            break
        offset += 100
    assert records[0] in rows and records[3] in rows and unassigned in rows

    # 更新后任务应从旧状态筛选结果中消失，并出现在新状态结果中。
    assert client.patch(f"/tasks/{records[0]['id']}/status", json={"status": "done"}).status_code == 200
    todo = client.get("/tasks", params={"status": "todo", "assignee_id": employee_id}).json()
    done = client.get("/tasks", params={"status": "done", "assignee_id": employee_id}).json()
    assert [row["id"] for row in todo] == [records[3]["id"]]
    assert [row["id"] for row in done] == [records[0]["id"], records[2]["id"]]


def test_mysql_update_rolls_back_after_real_flush(api_mysql, monkeypatch):
    client, title, _, _ = api_mysql
    before = create_test_task(client, title)
    original_refresh = Session.refresh
    observed_status = []

    def fail_after_flush(session, instance, *args, **kwargs):
        if isinstance(instance, Task) and instance.id == before["id"]:
            # 已真实执行 UPDATE，在当前事务中读到新值，再故意失败以验证回滚。
            observed_status.append(session.scalar(select(Task.status).where(Task.id == instance.id)))
            raise OperationalError("private SQL", {}, RuntimeError("private driver detail"))
        return original_refresh(session, instance, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "refresh", fail_after_flush)
        response = client.patch(f"/tasks/{before['id']}/status", json={"status": "done"})
    assert observed_status == ["done"]
    assert response.status_code == 503
    assert "private" not in response.text
    assert client.get(f"/tasks/{before['id']}").json() == before
    assert client.get(f"/tasks/{before['id']}/history").json() == []
    # 回滚后新的请求仍可正常提交更新。
    recovered = client.patch(f"/tasks/{before['id']}/status", json={"status": "in_progress"})
    assert recovered.status_code == 200
    assert recovered.json()["updated_at"].endswith("Z")
    assert recovered.json() == {**before, "status": "in_progress", "updated_at": recovered.json()["updated_at"]}


def test_mysql_stats_filters_all_rows_and_unassigned_tasks(api_mysql):
    client, title, employee_id, _ = api_mysql
    baseline = client.get("/tasks/stats").json()
    records = [
        create_test_task(client, title, assignee_id=employee_id, status=status)
        for status in ("todo", "in_progress", "done") for _ in range(8)
    ]
    create_test_task(client, title)  # 未分配任务也必须计入全局统计。
    assigned = {"assignee_id": employee_id}
    response = client.get("/tasks/stats", params=assigned)
    assert response.status_code == 200
    assert response.json() == {"total": 24, "todo": 8, "in_progress": 8, "done": 8}
    page = client.get("/tasks", params={**assigned, "offset": 20, "limit": 1})
    assert page.json() == [records[20]]
    assert client.get("/tasks/stats", params={**assigned, "offset": 20, "limit": 1}).json() == response.json()
    for status in ("todo", "in_progress", "done"):
        filters = {**assigned, "status": status}
        expected = {"total": 8, "todo": 0, "in_progress": 0, "done": 0, status: 8}
        assert client.get("/tasks/stats", params=filters).json() == expected
        assert len(client.get("/tasks", params=filters).json()) == expected["total"]
    assert client.get("/tasks/stats", params={"assignee_id": 2147483647}).json() == {
        "total": 0, "todo": 0, "in_progress": 0, "done": 0,
    }
    assert client.get("/tasks/stats").json() == {
        "total": baseline["total"] + 25,
        "todo": baseline["todo"] + 9,
        "in_progress": baseline["in_progress"] + 8,
        "done": baseline["done"] + 8,
    }


def test_mysql_create_update_refresh_statistics_flow(api_mysql):
    client, title, employee_id, _ = api_mysql
    filters = {"assignee_id": employee_id}
    assert client.get("/tasks/stats", params=filters).json()["total"] == 0
    created = create_test_task(client, title, assignee_id=employee_id)
    for status in ("todo", "in_progress", "done"):
        if status != "todo":
            updated = client.patch(f"/tasks/{created['id']}/status", json={"status": status})
            assert updated.status_code == 200
        # 独立 GET 模拟刷新后重新读取，不能依赖 PATCH 返回值自行累计。
        detail = client.get(f"/tasks/{created['id']}").json()
        listing = client.get("/tasks", params=filters).json()
        assert listing == [detail] and detail["status"] == status
        assert client.get("/tasks/stats", params=filters).json() == {
            "total": 1, "todo": 0, "in_progress": 0, "done": 0, status: 1,
        }
    assert client.patch(f"/tasks/{created['id']}/status", json={"status": "done"}).status_code == 200
    assert client.get("/tasks/stats", params=filters).json()["total"] == 1
    assert client.get("/tasks/stats", params={**filters, "status": "todo"}).json() == {
        "total": 0, "todo": 0, "in_progress": 0, "done": 0,
    }


def test_mysql_deleted_assignee_reassignment_and_clear_flow(api_mysql):
    client, title, first_id, department_id = api_mysql
    second = client.post('/employees', json={'name': title, 'department_id': department_id}).json()
    task = create_test_task(client, title, assignee_id=first_id, status='done', description='负责人修改不改变其他内容')
    global_counts = client.get('/tasks/stats').json()
    assert client.delete(f'/employees/{first_id}').status_code == 204
    unassigned = client.get('/tasks', params={'unassigned': True, 'status': 'done'}).json()
    assert any(row['id'] == task['id'] for row in unassigned)
    before_counts = client.get('/tasks/stats', params={'unassigned': True, 'status': 'done'}).json()
    response = client.patch(f"/tasks/{task['id']}/assignee", json={'assignee_id': second['id']})
    assert response.status_code == 200
    assert response.json()['updated_at'].endswith('Z')
    assert response.json() == {**task, 'assignee_id': second['id'], 'updated_at': response.json()['updated_at']}
    assert client.get(f"/tasks/{task['id']}").json() == response.json()
    assert not any(row['id'] == task['id'] for row in client.get('/tasks?unassigned=true').json())
    assert client.get('/tasks/stats', params={'assignee_id': second['id']}).json() == {'total': 1, 'todo': 0, 'in_progress': 0, 'done': 1}
    assert client.patch(f"/tasks/{task['id']}/assignee", json={'assignee_id': second['id']}).json() == response.json()
    assert client.patch(f"/tasks/{task['id']}/assignee", json={'assignee_id': None}).status_code == 200
    assert client.get('/tasks/stats', params={'unassigned': True, 'status': 'done'}).json() == before_counts
    assert client.get('/tasks/stats').json() == global_counts
    assert client.patch(f"/tasks/{task['id']}/assignee", json={'assignee_id': first_id}).status_code == 422
    assert client.get(f"/tasks/{task['id']}").json()['assignee_id'] is None


def test_mysql_assignee_update_rolls_back_after_flush(api_mysql, monkeypatch):
    client, title, employee_id, _ = api_mysql
    task = create_test_task(client, title)
    original = Session.refresh
    observed = []
    def fail(session, instance, *args, **kwargs):
        if isinstance(instance, Task) and instance.id == task['id']:
            observed.append(session.scalar(select(Task.assignee_id).where(Task.id == instance.id)))
            raise OperationalError('private SQL', {}, RuntimeError('private'))
        return original(session, instance, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'refresh', fail)
        assert client.patch(f"/tasks/{task['id']}/assignee", json={'assignee_id': employee_id}).status_code == 503
    assert observed == [employee_id]
    assert client.get(f"/tasks/{task['id']}").json() == task
