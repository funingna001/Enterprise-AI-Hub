from datetime import timedelta
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models import Task, TaskHistory, UserAccount
from app.models.proposal import ProposalEvent
from app.services import agent_proposals as service
from test_identity_mysql import database, login

pytestmark = pytest.mark.mysql
BASE = "/agent/proposals"


def submit(client, intent, **extra):
    payload = {"request_id": str(uuid4()), "intent": intent, **extra}
    response = client.post(BASE, json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def act(client, row, action, **extra):
    return client.post(f"{BASE}/{row['id']}/{action}", json={"digest": row["digest"], **extra})


def test_creation_confirmation_replay_and_history(database):
    app, factory, accounts, *_ = database
    with TestClient(app) as client, TestClient(app) as other:
        login(client, accounts["admin"])
        login(other, accounts["lead"])
        intent = {"operation":"create", "title":"阶段八演示任务"}
        key = str(uuid4())
        row = submit(client, intent, request_id=key)
        assert submit(client, intent, request_id=key)["id"] == row["id"]
        assert act(client, row, "execute").status_code == 409
        assert act(other, row, "confirm").status_code == 404
        assert act(client, row, "confirm", title="篡改").status_code == 422
        assert act(client, row, "confirm", digest="0"*64).status_code == 409
        before = client.get("/tasks/stats").json()["total"]
        assert act(client, row, "confirm").json()["state"] == "confirmed"
        first = act(client, row, "execute").json()
        assert first["state"] == "executed"
        assert act(client, row, "execute").json() == first
        assert client.get("/tasks/stats").json()["total"] == before + 1
        with factory() as session:
            task_id = first["result_id"]
            assert session.get(Task, task_id).title == intent["title"]
            assert session.scalar(select(TaskHistory.source).where(TaskHistory.task_id == task_id)) == "agent_create"
            assert list(session.scalars(select(ProposalEvent.state).where(
                ProposalEvent.proposal_id == row["id"]).order_by(ProposalEvent.id))) == [
                    "pending", "confirmed", "executing", "executed"]


@pytest.mark.parametrize("case", ["expiry", "permission", "stale", "rollback", "replace", "reject", "cancel", "assign", "status"])
def test_proposal_guards(database, monkeypatch, case):
    app, factory, accounts, tasks, departments, employees = database
    with TestClient(app) as client:
        login(client, accounts["lead"])
        intent = {"operation":"status", "task_id":tasks["mine"].id, "status":"done"}
        if case == "assign":
            intent = {"operation":"assign", "task_id":tasks["mine"].id, "assignee_id":employees[0].id}
        row = submit(client, intent)
        if case in ("reject", "cancel"):
            assert act(client, row, case).status_code == 200
            assert act(client, row, "execute").status_code == 409
            return
        assert act(client, row, "confirm").status_code == 200
        if case == "expiry":
            now = service.utc_now()
            monkeypatch.setattr(service, "utc_now", lambda: now + timedelta(minutes=6))
        elif case == "permission":
            with factory() as session, session.begin():
                session.get(UserAccount, accounts["lead"].id).role = "employee"
        elif case == "stale":
            assert client.patch(f"/tasks/{intent['task_id']}/status", json={"status":"in_progress"}).status_code == 200
        elif case == "replace":
            submit(client, {**intent, "status":"in_progress"}, replaces=row["id"])
        elif case == "rollback":
            def fail(*args):
                raise SQLAlchemyError("simulated failure after task write")
            monkeypatch.setattr(service, "add_audit", fail)
        response = act(client, row, "execute")
        if case in ("assign", "status"):
            assert response.json()["state"] == "executed", response.text
            history = client.get(f"/tasks/{intent['task_id']}/history").json()
            assert any(h["source"] == "agent_" + intent["operation"] for h in history)
        elif case == "rollback":
            assert response.status_code == 503
            assert client.get(f"/tasks/{intent['task_id']}").json()["status"] == "todo"
            assert client.get(f"{BASE}/{row['id']}").json()["state"] == "failed"
            assert not client.get(f"/tasks/{intent['task_id']}/history").json()
        else:
            assert response.status_code == 409, response.text
