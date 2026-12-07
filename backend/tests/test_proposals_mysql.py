from datetime import timedelta
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from agentcore import ChatCompletionsAdapter, ToolCall
from sqlalchemy.exc import SQLAlchemyError

from app.models import AuditLog, Task, TaskHistory, UserAccount
from app.models.agent import AgentRun
from app.models.proposal import Proposal, ProposalEvent
from app.services import agent_proposals as service
from test_identity_mysql import database, login

pytestmark = pytest.mark.mysql
BASE = "/agent/proposals"


@pytest.mark.parametrize("case", ["execute", "revoke", "conflict", "invalid", "cancel", "revoke_before_preview"])
def test_model_creation_preview(database, monkeypatch, case):
    app, factory, accounts, *_ = database
    app.state.database.factory = factory
    app.state.settings = app.state.settings.model_copy(update={"rag_chat_url": "http://fixture.invalid",
                                                               "rag_chat_model": "fixture"})
    title = "核对预览-" + uuid4().hex[:8]
    args = {"title": title, "description": "核对收据", "priority": "high", "due_date": "2099-01-01"}
    async def complete(self, messages, tools, *, remaining_seconds):
        assert [tool["name"] for tool in tools] == ["propose_task_create"]
        if len(messages) == 1:
            if case == "invalid":
                return (ToolCall("bad", "propose_task_create", {**args, "operation": "execute"}),)
            repeated = {**args, "title": "不同参数"} if case == "conflict" else args
            return (ToolCall("one", "propose_task_create", args), ToolCall("two", "propose_task_create", repeated))
        if case == "cancel":
            with factory() as session:
                rid = session.scalar(select(AgentRun.id).where(AgentRun.request_id == payload["request_id"]))
            assert other_session.post(f"/agent/runs/{rid}/cancel").is_success
        elif case == "revoke_before_preview":
            with factory() as session, session.begin():
                session.get(UserAccount, accounts["lead"].id).role = "employee"
        return "预览字段已准备"
    monkeypatch.setattr(ChatCompletionsAdapter, "complete", complete)
    with TestClient(app) as lead, TestClient(app) as other, TestClient(app) as other_session:
        login(lead, accounts["lead"])
        login(other_session, accounts["lead"])
        login(other, accounts["admin"])
        def proposals():
            with factory() as session:
                return session.scalar(select(func.count(Proposal.id)).where(Proposal.actor_id == accounts["lead"].id))
        initial = proposals()
        before = lead.get("/tasks/stats").json()["total"]
        payload = {"planner":"agentcore", "purpose":"create_proposal", "question":title, "request_id":str(uuid4())}
        response = lead.post("/agent/runs", json=payload)
        assert response.status_code == 202, response.text
        run_id = response.json()["id"]
        run = lead.get(f"/agent/runs/{run_id}").json()
        if case != "revoke_before_preview":
            assert lead.get("/tasks/stats").json()["total"] == before
        if case in {"invalid", "conflict", "cancel", "revoke_before_preview"}:
            assert run["state"] == ("cancelled" if case == "cancel" else "failed")
            assert run["steps"] == [] and proposals() == initial
            return
        assert run["state"] == "completed" and len(run["steps"]) == 1
        assert lead.post("/agent/runs", json=payload).json()["id"] == run_id
        assert proposals() == initial + 1
        pid = run["steps"][0]["summary"]["proposal_id"]
        row = lead.get(f"{BASE}/{pid}").json()
        assert row["state"] == "pending" and row["result_id"] is None
        assert all(row["preview"]["target"][k] == v for k, v in args.items())
        assert act(other, row, "confirm").status_code == 404
        assert act(lead, row, "execute").status_code == 409
        assert act(lead, row, "confirm").json()["state"] == "confirmed"
        assert lead.get("/tasks/stats").json()["total"] == before
        if case == "revoke":
            with factory() as session, session.begin():
                session.get(UserAccount, accounts["lead"].id).role = "employee"
            assert act(lead, row, "execute").status_code == 409
            assert lead.get(f"{BASE}/{pid}").json()["state"] == "invalidated"
            with factory() as session:
                assert session.scalar(select(Task.id).where(Task.title == title)) is None
            return
        first = act(lead, row, "execute").json()
        assert first["state"] == "executed" and act(lead, row, "execute").json() == first
        task = first["result_id"]
        assert lead.get("/tasks/stats").json()["total"] == before + 1
        history = lead.get(f"/tasks/{task}/history").json()
        entry, = history
        assert (entry["source"], entry["actor_id"], entry["new_value"]) == ("agent_create", accounts["lead"].id, title)
        with factory() as session:
            audit, = session.scalars(select(AuditLog).where(AuditLog.action == "agent_create",
                AuditLog.resource == "task", AuditLog.resource_id == task)).all()
            assert audit.actor_id == accounts["lead"].id and audit.result == "success"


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
