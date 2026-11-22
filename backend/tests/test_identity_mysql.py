"""Exercise real cookie sessions, two tenant boundaries and rollback on isolated MySQL."""
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import SESSION_COOKIE, hash_password, token_digest, utc_now
from app.db.dependencies import get_session
from app.db.testing import create_test_database_engine
from app.main import create_app
from app.models import AuditLog, Department, Employee, LoginSession, Organization, Task, TaskComment, TaskHistory, UserAccount
from app.schemas.task import beijing_today
from app.schemas.identity import AccountCreate
from scripts.accounts import bootstrap

pytestmark = pytest.mark.mysql
PASSWORD = "local integration test password"


@pytest.fixture
def database(test_database_settings):
    engine = create_test_database_engine(test_database_settings)
    tag = uuid4().hex

    def snapshot():
        with engine.connect() as connection:
            models = (Organization, Department, Employee, Task, UserAccount, LoginSession, AuditLog, TaskHistory, TaskComment)
            return tuple(connection.scalar(select(func.count()).select_from(model)) for model in models)

    try:
        before = snapshot()
        with engine.connect() as connection:
            transaction = connection.begin()

            def session_factory():
                return Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)

            def override():
                with session_factory() as session:
                    yield session

            hashed = hash_password(PASSWORD)
            with session_factory() as session, session.begin():
                orgs = [Organization(slug=f"{tag}-{i}", name=f"组织 {i}") for i in range(2)]
                session.add_all(orgs)
                session.flush()
                org, other_org = (entry.id for entry in orgs)
                departments = [Department(organization_id=owner, name=name) for owner, name in (
                    (org, "研发部"), (org, "市场部"), (other_org, "研发部"),
                )]
                session.add_all(departments)
                session.flush()
                dep, sibling_dep, other_dep = (entry.id for entry in departments)
                employees = [Employee(organization_id=owner, department_id=department, name=name)
                             for owner, department, name in (
                                 (org, dep, "员工一"), (org, dep, "同部门员工"),
                                 (org, sibling_dep, "不同部门员工"), (other_org, other_dep, "外组织员工"),
                             )]
                session.add_all(employees)
                session.flush()
                employee, peer, sibling, other_employee = (entry.id for entry in employees)
                accounts = {}
                for key, organization_id, role, employee_id in (
                    ("admin", org, "org_admin", None), ("lead", org, "department_lead", employee),
                    ("employee", org, "employee", peer), ("other", other_org, "org_admin", None),
                ):
                    entry = UserAccount(organization_id=organization_id, username=f"{key}-{tag}",
                                        role=role, employee_id=employee_id, password_hash=hashed, active=True)
                    session.add(entry)
                    accounts[key] = entry
                tasks = {}
                for key, organization_id, department_id, assignee_id in (
                    ("mine", org, dep, peer), ("lead", org, dep, employee),
                    ("sibling", org, sibling_dep, sibling), ("other", other_org, other_dep, other_employee),
                    ("pool", org, None, None),
                ):
                    entry = Task(organization_id=organization_id, department_id=department_id,
                                 assignee_id=assignee_id, title=f"任务 {key}")
                    session.add(entry)
                    tasks[key] = entry
                session.flush()
            app = create_app()
            app.dependency_overrides[get_session] = override
            try:
                yield app, session_factory, accounts, tasks, departments, employees
            finally:
                transaction.rollback()
        assert snapshot() == before
    finally:
        engine.dispose()


def login(client, account):
    response = client.post("/auth/login", json={"username": account.username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    assert "password" not in response.text
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert response.headers["cache-control"] == "no-store"
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return response.json()


def ids(response):
    assert response.status_code == 200, response.text
    return {row["id"] for row in response.json()}


def test_role_scopes_mutations_statistics_and_audit(database):
    app, session_factory, accounts, tasks, departments, employees = database
    main, sibling_dep, external = departments
    lead_employee, employee, sibling, foreign_employee = employees
    with TestClient(app) as client:
        assert client.get("/tasks").status_code == 401
        assert login(client, accounts["employee"])["department_id"] == main.id
        assert ids(client.get("/departments")) == {main.id}
        assert ids(client.get("/employees")) == {employee.id}
        assert ids(client.get("/tasks")) == {tasks["mine"].id}
        assert client.get("/tasks/stats").json()["total"] == 1
        assert client.get(f"/tasks/{tasks['lead'].id}").status_code == 404
        assert client.patch(f"/tasks/{tasks['mine'].id}/status", json={"status": "done"}).status_code == 200
        assert client.patch(f"/tasks/{tasks['mine'].id}/assignee", json={"assignee_id": None}).status_code == 403
        assert client.post("/tasks", json={"title": "denied"}).status_code == 403
        assert client.post("/departments", json={"name": "denied"}).status_code == 403
        assert client.get("/audit-logs").status_code == 403
        cookie = client.cookies.get(SESSION_COOKIE)
        assert client.post("/auth/logout").status_code == 204
        assert client.get("/tasks", headers={"Cookie": f"{SESSION_COOKIE}={cookie}"}).status_code == 401

    with TestClient(app) as client:
        login(client, accounts["lead"])
        assert ids(client.get("/employees")) == {lead_employee.id, employee.id}
        assert ids(client.get("/tasks")) == {tasks["mine"].id, tasks["lead"].id}
        assert client.get("/tasks/stats").json()["total"] == 2
        assert client.get(f"/tasks/{tasks['sibling'].id}").status_code == 404
        assert client.post("/tasks", json={"title": "blocked", "department_id": sibling_dep.id}).status_code == 422
        assert client.patch(f"/tasks/{tasks['mine'].id}/assignee", json={"assignee_id": sibling.id}).status_code == 422
        created = client.post("/tasks", json={"title": "department unassigned"})
        assert created.status_code == 201 and created.json()["department_id"] == main.id
        assert client.delete(f"/tasks/{created.json()['id']}").status_code == 403
        assert client.post("/auth/logout").status_code == 204

    with TestClient(app) as client:
        login(client, accounts["admin"])
        assert ids(client.get("/departments")) == {main.id, sibling_dep.id}
        assert ids(client.get("/employees")) == {lead_employee.id, employee.id, sibling.id}
        assert tasks["other"].id not in ids(client.get("/tasks", params={"organization_id": external.organization_id}))
        assert client.get("/tasks/stats", params={"assignee_id": foreign_employee.id}).json()["total"] == 0
        assert client.get("/tasks/stats").json() == {"total": 5, "todo": 4, "in_progress": 0, "done": 1}
        for resource, item, payload in [
            ("departments", external, {"name": "blocked"}),
            ("employees", foreign_employee, {"name": "blocked"}),
        ]:
            path = f"/{resource}/{item.id}"
            assert client.get(path).status_code == 404
            assert client.patch(path, json=payload).status_code == 404
            assert client.delete(path).status_code == 404
        for suffix, payload in [("status", {"status": "done"}), ("assignee", {"assignee_id": None})]:
            assert client.patch(f"/tasks/{tasks['other'].id}/{suffix}", json=payload).status_code == 404
        assert client.get(f"/tasks/{tasks['other'].id}").status_code == 404
        assert client.delete(f"/tasks/{tasks['other'].id}").status_code == 404
        assert client.post("/employees", json={"name": "blocked", "department_id": external.id}).status_code == 422
        assert client.patch(f"/employees/{employee.id}", json={"department_id": external.id}).status_code == 422
        assert client.post("/tasks", json={"title": "blocked", "assignee_id": foreign_employee.id}).status_code == 422
        assert client.patch(f"/tasks/{tasks['mine'].id}/assignee", json={"assignee_id": foreign_employee.id}).status_code == 422
        assert client.post("/tasks", json={"title": "blocked", "organization_id": external.organization_id}).status_code == 422
        assert client.post("/departments", json={"name": main.name}).status_code == 409
        assert client.delete(f"/tasks/{tasks['pool'].id}").status_code == 204
        assert client.get(f"/tasks/{tasks['pool'].id}").status_code == 404
        audit = client.get("/audit-logs").json()
        assert any(row["actor_id"] == accounts["employee"].id and row["action"] == "assign"
                   and row["resource_id"] == tasks["mine"].id and row["result"] == "denied" for row in audit)
        assert any(row["actor_id"] == accounts["admin"].id and row["action"] == "delete"
                   and row["resource_id"] == tasks["pool"].id and row["result"] == "success" for row in audit)
        assert all("password" not in row and "token" not in row for row in audit)
        assert client.post("/auth/logout").status_code == 204

    with TestClient(app) as client:
        login(client, accounts["other"])
        assert ids(client.get("/tasks")) == {tasks["other"].id}
        assert client.get("/tasks/stats").json()["total"] == 1
        assert ids(client.get("/departments")) == {external.id}
        assert all(row["actor_id"] == accounts["other"].id for row in client.get("/audit-logs").json())


def test_revocation_expiry_binding_and_csrf(database):
    app, session_factory, accounts, tasks, departments, employees = database
    with TestClient(app) as admin, TestClient(app) as worker:
        login(admin, accounts["admin"])
        login(worker, accounts["employee"])
        new_user = "new-" + uuid4().hex
        created_account = admin.post("/accounts", json={
            "username": new_user.upper(), "role": "employee", "employee_id": employees[2].id,
            "password": PASSWORD,
        })
        assert created_account.status_code == 201 and created_account.json()["username"] == new_user
        assert PASSWORD not in created_account.text
        with TestClient(app) as created_client:
            assert created_client.post("/auth/login", json={"username": new_user, "password": PASSWORD}).status_code == 200
            assert ids(created_client.get("/tasks")) == {tasks["sibling"].id}
        account_path = f"/accounts/{accounts['employee'].id}"
        employee_path = f"/employees/{employees[1].id}"
        assert admin.patch(account_path, json={"employee_id": employees[-1].id}).status_code == 422
        assert admin.patch(f"/accounts/{accounts['admin'].id}", json={"active": False}).status_code == 409
        assert admin.patch(f"/accounts/{accounts['other'].id}", json={"active": False}).status_code == 404
        assert admin.delete(employee_path).status_code == 409
        csrf = admin.headers.pop("X-CSRF-Token")
        assert admin.patch(account_path, json={"active": False}).status_code == 403
        admin.headers["X-CSRF-Token"] = csrf
        assert admin.patch(account_path, json={"active": False},
                           headers={"Origin": "https://unknown.invalid"}).status_code == 403
        assert admin.patch(account_path, json={"active": False}).status_code == 200
        assert worker.get("/auth/me").status_code == 401
        assert worker.post("/auth/login", json={"username": accounts["employee"].username, "password": PASSWORD}).status_code == 401
        assert admin.patch(account_path, json={"active": True}).status_code == 200
        login(worker, accounts["employee"])
        cookie = worker.cookies.get(SESSION_COOKIE)
        with session_factory() as session, session.begin():
            digest = token_digest(cookie)
            assert session.scalar(select(LoginSession.token_digest).where(LoginSession.token_digest == digest)) == digest
            session.execute(update(LoginSession).where(LoginSession.token_digest == digest)
                            .values(expires_at=utc_now() - timedelta(seconds=1)))
        assert worker.get("/tasks").status_code == 401
        login(worker, accounts["employee"])
        unbound = admin.patch(account_path, json={"employee_id": None, "active": True})
        assert unbound.status_code == 200 and unbound.json()["active"] is False
        assert worker.get("/tasks").status_code == 401
        assert admin.delete(employee_path).status_code == 204
        task = admin.get(f"/tasks/{tasks['mine'].id}").json()
        assert task["assignee_id"] is None and task["department_id"] == departments[0].id
        assert admin.patch(f"/tasks/{tasks['lead'].id}/assignee",
                           json={"assignee_id": employees[2].id}).json()["department_id"] == departments[1].id


def test_two_users_collaborate_on_task(database):
    app, _, accounts, _, _, employees = database
    today = beijing_today()
    yesterday = (today - timedelta(days=1)).isoformat()
    with TestClient(app) as lead, TestClient(app) as worker, TestClient(app) as outsider:
        login(lead, accounts["lead"])
        login(worker, accounts["employee"])
        login(outsider, accounts["other"])
        created = lead.post("/tasks", json={"title": "交接%_任务", "description": "旧描述",
                            "assignee_id": employees[1].id, "due_date": today.isoformat()})
        assert created.status_code == 201
        path = created.headers["location"]

        def counts(expected, **filters):
            query = {"keyword": "%_", **filters}
            rows = lead.get("/tasks", params=query).json()
            assert len(rows) == expected
            stats = lead.get("/tasks/stats", params=query).json()
            assert stats == {"total": expected, **{state: sum(r["status"] == state for r in rows)
                            for state in ("todo", "in_progress", "done")}}

        counts(1, due_from=today.isoformat(), due_to=today.isoformat())
        counts(0, overdue=True)
        assert worker.patch(path, json={"title": "越权编辑"}).status_code == 403
        assert worker.patch(path + "/archive", json={"archived": True}).status_code == 403
        assert worker.post(path + "/comments", json={"body": "伪造", "actor_id": accounts["lead"].id}).status_code == 422
        comment = worker.post(path + "/comments", json={"body": "  已接手  "})
        assert comment.status_code == 201
        entry = comment.json()
        assert (entry["actor_id"], entry["username"], entry["body"]) == (accounts["employee"].id, accounts["employee"].username, "已接手")
        assert lead.get(path + "/comments").json() == [entry]
        assert outsider.get(path + "/history").status_code == outsider.get(path + "/comments").status_code == 404
        assert outsider.post(path + "/comments", json={"body": "不可见"}).status_code == 404
        assert worker.patch(path + "/status", json={"status": "done"}).status_code == 200
        assert lead.patch(path, json={"due_date": yesterday}).status_code == 200
        counts(0, overdue=True)
        assert worker.patch(path + "/status", json={"status": "in_progress"}).status_code == 200
        counts(1, overdue=True)
        assert lead.patch(path, json={"title": "交接%_新标题", "description": None, "priority": "high"}).status_code == 200
        assert lead.patch(path, json={"due_date": (today - timedelta(days=2)).isoformat()}).status_code == 422
        changed = lead.patch(path, json={"assignee_id": employees[0].id, "due_date": None}).json()
        assert changed["due_date"] is changed["description"] is None and changed["priority"] == "high"
        counts(0, overdue=True)
        assert worker.get(path).status_code == worker.get(path + "/comments").status_code == 404
        assert worker.post(path + "/comments", json={"body": "移交后"}).status_code == 404
        archived = lead.patch(path + "/archive", json={"archived": True}).json()
        assert archived["archived_at"] and archived["status"] == "in_progress"
        counts(0)
        counts(1, archived=True)
        assert lead.patch(path + "/archive", json={"archived": True}).json() == archived
        for url, body in ((path, {"title": "冻结"}), (path + "/assignee", {"assignee_id": None}),
                          (path + "/status", {"status": "todo"})):
            assert lead.patch(url, json=body).status_code == 409
        assert lead.post(path + "/comments", json={"body": "冻结"}).status_code == 409
        assert lead.get(path + "/comments").json() == [entry]
        assert lead.patch(path + "/archive", json={"archived": False}).json()["archived_at"] is None
        counts(1)
        counts(0, archived=True)
        history = lead.get(path + "/history").json()
        assert [h["source"] for h in history].count("archive") == 1
        assert history[0]["source"] == "restore"
        assert all(h["created_at"].endswith("Z") for h in history)
        assert {(h["field"], h["old_value"], h["new_value"], h["actor_id"]) for h in history} >= {
            ("status", "todo", "done", accounts["employee"].id),
            ("due_date", yesterday, None, accounts["lead"].id),
            ("assignee_id", str(employees[1].id), str(employees[0].id), accounts["lead"].id),
        }
        assert lead.get(path + "/history?offset=1&limit=2").json() == history[1:3]


def test_database_rejects_cross_organization_references(database):
    _, session_factory, accounts, tasks, departments, employees = database
    initial = accounts["admin"].organization_id
    for invalid in [
        Employee(organization_id=initial, name="blocked", department_id=departments[-1].id),
        Task(organization_id=initial, title="blocked", department_id=departments[-1].id),
        Task(organization_id=initial, title="blocked", department_id=departments[0].id, assignee_id=employees[-1].id),
    ]:
        with pytest.raises(IntegrityError), session_factory() as session, session.begin():
            session.add(invalid)
            session.flush()


def test_local_bootstrap_creates_only_the_first_admin(database):
    app, session_factory, *_ = database
    slug = "boot-" + uuid4().hex
    payload = AccountCreate(username=slug, password=PASSWORD, role="org_admin")
    with session_factory() as session:
        bootstrap(session, slug, "Bootstrap integration organization", payload)
        with pytest.raises(ValueError, match="已有有效管理员"):
            bootstrap(session, slug, None, payload)
    with TestClient(app) as client:
        session = login(client, payload)
        assert session["role"] == "org_admin"
        assert session["organization_name"] == "Bootstrap integration organization"
        assert ids(client.get("/tasks")) == set()
