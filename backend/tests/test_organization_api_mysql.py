"""Real MySQL organization CRUD; the fixture rolls back every test write."""
import os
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


pytestmark = [
    pytest.mark.mysql,
    pytest.mark.skipif(os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="真实 MySQL 组织接口测试需显式启用"),
]


@pytest.fixture
def organization_mysql(test_database_settings):
    settings = test_database_settings
    engine = create_test_database_engine(settings)

    def snapshot():
        with engine.connect() as connection:
            return {
                model.__tablename__: connection.execute(select(model.__table__).order_by(model.id)).all()
                for model in (Department, Employee, Task)
            }

    marker = "[组织接口回滚]" + uuid4().hex
    try:
        assert initialize_database(engine) == [], "请先执行 scripts.migrate --target test upgrade --apply"
        before = snapshot()
        try:
            with engine.connect() as connection:
                transaction = connection.begin()

                def override_session():
                    with Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
                        yield session

                with Session(bind=connection, join_transaction_mode="create_savepoint") as session, session.begin():
                    organization = Organization(slug=uuid4().hex, name=marker)
                    session.add(organization)
                    session.flush()
                    owner = UserAccount(organization_id=organization.id, username=uuid4().hex,
                                        role="org_admin", active=True, password_hash="unused-fixture")
                    session.add(owner)
                    session.flush()
                    actor = Actor(owner.id, organization.id, "org_admin")
                app = create_app()
                app.dependency_overrides[resolve_actor] = lambda: actor
                app.dependency_overrides[get_session] = override_session
                try:
                    with TestClient(app) as client:
                        yield client, marker
                finally:
                    transaction.rollback()
        finally:
            # 新连接比较全部原有记录，证明真实 service commit 未越过测试外层事务。
            assert snapshot() == before
    finally:
        engine.dispose()


def create_department(client, name):
    response = client.post("/departments", json={"name": name})
    assert response.status_code == 201, response.text
    assert response.headers["location"] == f"/departments/{response.json()['id']}"
    return response.json()


def create_employee(client, name, department_id):
    response = client.post("/employees", json={"name": name, "department_id": department_id})
    assert response.status_code == 201, response.text
    assert response.headers["location"] == f"/employees/{response.json()['id']}"
    return response.json()


def create_task(client, title, employee_id):
    response = client.post("/tasks", json={"title": title, "assignee_id": employee_id, "status": "in_progress"})
    assert response.status_code == 201
    return response.json()


def test_mysql_complete_organization_and_task_lifecycle(organization_mysql):
    client, marker = organization_mysql
    first = create_department(client, "  " + marker + "甲部  ")
    second = create_department(client, marker + "乙部")
    assert first["name"] == marker + "甲部"
    employee = create_employee(client, "  " + marker + "员工  ", first["id"])
    assert employee["name"] == marker + "员工"
    assert client.get(f"/departments/{first['id']}").json() == first
    assert client.get(f"/employees/{employee['id']}").json() == employee
    blocked = client.delete(f"/departments/{first['id']}")
    assert blocked.status_code == 409 and "员工" in blocked.json()["detail"]
    moved = client.patch(f"/employees/{employee['id']}", json={"department_id": second["id"]})
    assert moved.status_code == 200
    assert moved.json() == {**employee, "department_id": second["id"]}
    task = create_task(client, marker + "任务", employee["id"])
    totals = client.get("/tasks/stats").json()
    assert client.get("/tasks/stats", params={"assignee_id": employee["id"]}).json() == {
        "total": 1, "todo": 0, "in_progress": 1, "done": 0,
    }
    assert client.delete(f"/departments/{first['id']}").status_code == 204
    removed = client.delete(f"/employees/{employee['id']}")
    assert removed.status_code == 204 and removed.content == b""
    assert client.get(f"/employees/{employee['id']}").status_code == 404
    changed = client.get(f"/tasks/{task['id']}").json()
    assert changed["updated_at"].endswith("Z")
    assert changed == {**task, "assignee_id": None, "updated_at": changed["updated_at"]}
    entry = client.get(f"/tasks/{task['id']}/history").json()[0]
    assert (entry["source"], entry["old_value"], entry["new_value"]) == ("employee_delete", str(employee["id"]), None)
    assert client.get("/tasks/stats").json() == totals
    assert client.get("/tasks", params={"assignee_id": employee["id"]}).json() == []
    assert client.get("/tasks/stats", params={"assignee_id": employee["id"]}).json() == {
        "total": 0, "todo": 0, "in_progress": 0, "done": 0,
    }
    assert client.delete(f"/departments/{second['id']}").status_code == 409
    assert client.delete(f"/tasks/{task['id']}").status_code == 204
    removed_department = client.delete(f"/departments/{second['id']}")
    assert removed_department.status_code == 204 and removed_department.content == b""
    assert client.delete(f"/employees/{employee['id']}").status_code == 404
    assert client.delete(f"/departments/{second['id']}").status_code == 404


def test_mysql_duplicate_department_and_partial_updates(organization_mysql):
    client, marker = organization_mysql
    first = create_department(client, marker + "平台")
    second = create_department(client, marker + "产品")
    duplicate = client.post("/departments", json={"name": "  " + first["name"] + "  "})
    assert duplicate.status_code == 409
    assert client.post("/departments", json={"name": first["name"].upper()}).status_code == 409
    assert client.patch(f"/departments/{first['id']}", json={"name": first["name"]}).json() == first
    assert client.patch(f"/departments/{second['id']}", json={"name": first["name"]}).status_code == 409
    assert client.get(f"/departments/{second['id']}").json() == second
    renamed = client.patch(f"/departments/{first['id']}", json={"name": marker + "新平台"})
    assert renamed.status_code == 200
    assert client.get(f"/departments/{first['id']}").json() == renamed.json()


def test_mysql_employee_names_may_repeat_and_omitted_fields_are_unchanged(organization_mysql):
    client, marker = organization_mysql
    first = create_department(client, marker + "甲")
    second = create_department(client, marker + "乙")
    employee = create_employee(client, marker + "同名", first["id"])
    duplicate_name = create_employee(client, employee["name"], first["id"])
    assert employee["id"] != duplicate_name["id"]
    task = create_task(client, marker + "任务", employee["id"])
    renamed = client.patch(f"/employees/{employee['id']}", json={"name": "  " + marker + "新名  "})
    assert renamed.status_code == 200
    assert renamed.json() == {**employee, "name": marker + "新名"}
    moved = client.patch(f"/employees/{employee['id']}", json={"department_id": second["id"]})
    assert moved.json() == {**renamed.json(), "department_id": second["id"]}
    changed = client.get(f"/tasks/{task['id']}").json()
    assert changed["updated_at"].endswith("Z")
    assert changed == {**task, "department_id": second["id"], "updated_at": changed["updated_at"]}
    for body in ({}, {"name": None}, {"department_id": None}, {"department_id": "1"}, {"name": "新名", "id": 1}):
        assert client.patch(f"/employees/{employee['id']}", json=body).status_code == 422
        assert client.get(f"/employees/{employee['id']}").json() == moved.json()
    invalid_department = client.patch(f"/employees/{employee['id']}", json={"department_id": 2147483647})
    assert invalid_department.status_code == 422
    assert client.get(f"/employees/{employee['id']}").json() == moved.json()
    assert client.post("/employees", json={"name": marker + "无效引用", "department_id": 2147483647}).status_code == 422


def test_mysql_name_capacity_and_directory_pagination(organization_mysql):
    client, marker = organization_mysql
    longest = marker + "部" * (100 - len(marker))
    first = create_department(client, longest)
    assert len(first["name"]) == 100
    created_departments = [first] + [create_department(client, marker + str(index)) for index in range(21)]
    created_employees = [create_employee(client, marker + "员" * (100 - len(marker)), first["id"])]
    created_employees += [create_employee(client, marker + str(index), first["id"]) for index in range(21)]
    for resource, created in (("departments", created_departments), ("employees", created_employees)):
        rows = []
        offset = 0
        while True:
            response = client.get(f"/{resource}", params={"offset": offset, "limit": 20})
            assert response.status_code == 200
            page = response.json()
            rows.extend(page)
            if len(page) < 20:
                break
            offset += 20
        identifiers = [row["id"] for row in rows]
        assert identifiers == sorted(set(identifiers))
        assert {row["id"] for row in created} <= set(identifiers)
        assert offset >= 20


@pytest.mark.parametrize("resource", ["departments", "employees"])
def test_mysql_update_failure_after_real_flush_rolls_back(organization_mysql, monkeypatch, resource):
    client, marker = organization_mysql
    department = create_department(client, marker + "部门")
    record = department if resource == "departments" else create_employee(client, marker + "员工", department["id"])
    model = Department if resource == "departments" else Employee
    new_name = marker + "更新后的名称"
    original_refresh = Session.refresh
    observed = []

    def fail_after_flush(session, instance, *args, **kwargs):
        if isinstance(instance, model) and instance.id == record["id"]:
            observed.append(session.scalar(select(model.name).where(model.id == instance.id)))
            raise OperationalError("private SQL", {}, RuntimeError("private details"))
        return original_refresh(session, instance, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "refresh", fail_after_flush)
        response = client.patch(f"/{resource}/{record['id']}", json={"name": new_name})
    assert observed == [new_name]
    assert response.status_code == 503 and "private" not in response.text
    assert client.get(f"/{resource}/{record['id']}").json() == record
    assert client.patch(f"/{resource}/{record['id']}", json={"name": new_name}).status_code == 200


@pytest.mark.parametrize("resource", ["departments", "employees"])
def test_mysql_delete_failure_restores_resource_and_foreign_key_effects(organization_mysql, monkeypatch, resource):
    client, marker = organization_mysql
    department = create_department(client, marker + "部门")
    record = department if resource == "departments" else create_employee(client, marker + "员工", department["id"])
    model = Department if resource == "departments" else Employee
    task = create_task(client, marker + "任务", record["id"]) if resource == "employees" else None
    original_flush = Session.flush
    observed = []

    def fail_after_delete(session, *args, **kwargs):
        target_deleted = any(isinstance(item, model) and item.id == record["id"] for item in session.deleted)
        result = original_flush(session, *args, **kwargs)
        if target_deleted:
            with session.no_autoflush:
                missing = session.scalar(select(func.count()).select_from(model).where(model.id == record["id"])) == 0
                assignee = session.scalar(select(Task.assignee_id).where(Task.id == task["id"])) if task else None
            observed.append((missing, assignee))
            raise OperationalError("private SQL", {}, RuntimeError("private details"))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(Session, "flush", fail_after_delete)
        response = client.delete(f"/{resource}/{record['id']}")
    assert observed == [(True, None)]
    assert response.status_code == 503 and "private" not in response.text
    assert client.get(f"/{resource}/{record['id']}").json() == record
    if task:
        assert client.get(f"/tasks/{task['id']}").json() == task
    assert client.delete(f"/{resource}/{record['id']}").status_code == 204


def test_mysql_foreign_key_blocks_delete_when_reference_precheck_misses_staff(organization_mysql, monkeypatch):
    client, marker = organization_mysql
    department = create_department(client, marker + "部门")
    employee = create_employee(client, marker + "员工", department["id"])
    original_scalar = Session.scalar

    def miss_employee_reference(session, statement, *args, **kwargs):
        descriptions = getattr(statement, "column_descriptions", ())
        if descriptions and descriptions[0].get("entity") is Employee:
            return None
        return original_scalar(session, statement, *args, **kwargs)

    with monkeypatch.context() as patch:
        # 模拟预检查之后才出现员工的时序，实际 DELETE 仍由真实 MySQL 外键拒绝。
        patch.setattr(Session, "scalar", miss_employee_reference)
        response = client.delete(f"/departments/{department['id']}")
    assert response.status_code == 409
    assert client.get(f"/departments/{department['id']}").json() == department
    assert client.get(f"/employees/{employee['id']}").json() == employee


def test_mysql_unique_constraint_still_blocks_duplicate_if_precheck_misses_it(organization_mysql, monkeypatch):
    client, marker = organization_mysql
    department = create_department(client, marker + "部门")
    original_scalar = Session.scalar

    def miss_department_duplicate(session, statement, *args, **kwargs):
        descriptions = getattr(statement, "column_descriptions", ())
        if descriptions and descriptions[0].get("entity") is Department:
            return None
        return original_scalar(session, statement, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "scalar", miss_department_duplicate)
        response = client.post("/departments", json={"name": department["name"]})
    assert response.status_code == 409
    assert client.get(f"/departments/{department['id']}").json() == department
