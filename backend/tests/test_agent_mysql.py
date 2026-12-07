import asyncio
import json
from uuid import uuid4
from unittest.mock import Mock
from agentcore import ToolCall
from fastapi.testclient import TestClient
import pytest
from app.core.security import SESSION_COOKIE
from app.services import agent, agentcore_tasks, rag
from app.services.document_index import MysqlIndex
from app.services.document_worker import process_one
from test_documents_mysql import TestVectors
from test_identity_mysql import database, login
from test_rag_mysql import worker

pytestmark = pytest.mark.mysql


def test_agent_lifecycle(database):
    app, factory, accounts, tasks, _, _ = database
    app.state.database.factory = factory
    with TestClient(app) as member, TestClient(app) as other:
        login(member, accounts["employee"])
        login(other, accounts["other"])
        payload = {"request_id": str(uuid4()), "question": "查看我的待办"}
        response = member.post('/agent/runs', json=payload)
        assert response.status_code == 202, response.text
        run_id = response.json()['id']
        path = f'/agent/runs/{run_id}'
        result = member.get(path)
        assert result.json()['state'] == 'completed', result.text
        assert result.json()['steps'][0]['result'][0]['id'] == tasks['mine'].id
        assert result.headers['cache-control'] == 'no-store'
        assert other.get(path).status_code == 404
        assert other.post(path + '/cancel').status_code == 404
        assert member.post('/agent/runs', json=payload).json()['id'] == run_id
        assert member.post('/agent/runs', json={**payload, 'question': '统计进度'}).status_code == 409
        with factory() as session:
            actor = agent.identity.authenticate(session, member.cookies.get(SESSION_COOKIE), lock=True)[0]
            queued, _ = agent.reserve(session, actor, agent_request())
        assert member.post(f'/agent/runs/{queued}/cancel').json()['state'] == 'cancelled'
        agent.execute(factory, app.state.settings, member.cookies.get(SESSION_COOKIE), queued, '待办')
        assert member.get(f'/agent/runs/{queued}').json()['state'] == 'cancelled'


def agent_request():
    from app.schemas.agent import AgentRequest
    return AgentRequest(request_id=uuid4(), question='待办')


@pytest.fixture
def model_tasks(database, monkeypatch):
    app, factory, *_ = database
    app.state.database.factory = factory
    app.state.settings = app.state.settings.model_copy(update={
        "rag_chat_model": "fixture", "rag_chat_url": "http://fixture.invalid",
    })
    observations = []

    def choose(name, arguments, before_tool=None):
        async def complete(self, messages, tools, *, remaining_seconds):
            allowed = {"knowledge_search"} if name == "knowledge_search" else {"my_tasks", "task_stats"}
            assert {tool["name"] for tool in tools} == allowed
            if len(messages) == 1:
                if before_tool:
                    before_tool()
                return (ToolCall("fixture-call", name, arguments),)
            assert messages[-1]["tool_call_id"] == "fixture-call"
            observations.append(json.loads(messages[-1]["content"]))
            return "模型已读取结果"
        monkeypatch.setattr(agentcore_tasks.ChatCompletionsAdapter, "complete", complete)

    return choose, observations


def submit_model(client, question, task_id=None):
    payload = {"planner": "agentcore", "question": question, "request_id": str(uuid4()), "task_id": task_id}
    submitted = client.post("/agent/runs", json=payload)
    assert submitted.status_code == 202, submitted.text
    path = f"/agent/runs/{submitted.json()['id']}"
    response = client.get(path)
    assert response.status_code == 200, response.text
    return payload, path, response.json()


def test_scoped_model_requires_chat_configuration(database):
    app, _, accounts, tasks, *_ = database
    app.state.settings = app.state.settings.model_copy(update={"rag_chat_url": None, "rag_chat_model": ""})
    with TestClient(app) as member:
        login(member, accounts["employee"])
        reply = member.post("/agent/runs", json={"planner": "agentcore", "task_id": tasks["mine"].id,
                                                 "question": "有哪些依据？", "request_id": str(uuid4())})
        assert reply.status_code == 503 and "配置聊天模型" in reply.json()["detail"]


@pytest.mark.parametrize("change", ["unlink", "private", "new_version"])
def test_model_task_knowledge(database, model_tasks, worker, monkeypatch, change):
    app, _, accounts, tasks, _, employees = database
    choose, observations = model_tasks
    choose("knowledge_search", {})
    provider = TestVectors()
    provider.embed = Mock(wraps=provider.embed)
    monkeypatch.setattr(rag, "HttpEmbeddings", lambda settings: provider)
    task = tasks["mine"].id
    question, excerpt = "报销期限是多少？", "报销期限为五天。"
    with TestClient(app) as owner, TestClient(app) as member, TestClient(app) as other:
        login(owner, accounts["lead"])
        login(member, accounts["employee"])
        login(other, accounts["other"])
        post = owner.post("/documents", params={"filename": "制度.md", "scope": "department"},
                          content=excerpt.encode())
        assert post.status_code == 201, post.text
        doc = post.json()["id"]
        assert process_one(worker, provider, MysqlIndex(), document_id=doc)
        link = f"/tasks/{task}/documents/{doc}"
        assert member.get(f"/documents/{doc}/versions/1/chunks/1").is_success
        _, _, empty = submit_model(member, question, task)
        assert empty["steps"][0]["result"] == observations[-1]
        assert observations[-1]["status"] == "insufficient" and observations[-1]["citations"] == []
        assert owner.put(link).status_code == 204
        # 普通任务内问答也使用摘录模式，隔离聊天模型措辞对引用对照的影响。
        with monkeypatch.context() as plain:
            plain.setattr(app.state.settings, "rag_chat_url", None)
            plain.setattr(app.state.settings, "rag_chat_model", "")
            direct = member.post("/rag/questions", json={"question": question, "task_id": task,
                                                         "request_id": str(uuid4())})
        assert direct.is_success
        before = provider.embed.call_count
        payload, path, run = submit_model(member, question, task)
        step, = run["steps"]
        assert run["state"] == "completed" and step["tool"] == "knowledge_search"
        assert step["result"] == observations[-1] == direct.json()
        source, = step["result"]["citations"]
        assert (source["document_id"], source["version"], source["line_start"], source["line_end"],
                source["text"]) == (doc, 1, 1, 1, excerpt)
        assert set(step["summary"]) == {"request_id"}
        assert member.post("/agent/runs", json=payload).json()["id"] == run["id"]
        assert other.post("/agent/runs", json=payload).status_code == 404
        assert other.get(path).status_code == 404
        assert len(observations) == 2 and provider.embed.call_count == before + 1

        if change == "unlink":
            assert owner.delete(link).status_code == 204
        elif change == "private":
            assert owner.patch(f"/documents/{doc}", json={"scope": "private"}).is_success
        else:
            assert owner.post(f"/documents/{doc}/versions", params={"filename": "制度.md"},
                              content="报销期限为三天。".encode()).status_code == 201
            assert process_one(worker, provider, MysqlIndex(), document_id=doc)
        before = provider.embed.call_count
        stale = member.get(path)
        assert stale.status_code == 409 and excerpt not in stale.text
        assert provider.embed.call_count == before
        _, fresh_path, fresh = submit_model(member, question, task)
        answer = fresh["steps"][0]["result"]
        if change == "new_version":
            assert "三天" in answer["answer"] and answer["citations"][0]["version"] == 2
        else:
            assert answer["status"] == "insufficient" and answer["citations"] == []
        assert owner.patch(f"/tasks/{task}/assignee", json={"assignee_id": employees[0].id}).is_success
        assert member.get(fresh_path).status_code == 404
        assert member.post("/agent/runs", json=payload).status_code == 404


def test_unlinked_excerpt_is_not_forwarded_to_next_model_call(database, model_tasks, worker, monkeypatch):
    app, _, accounts, tasks, *_ = database
    choose, observations = model_tasks
    choose("knowledge_search", {})
    provider = TestVectors()
    monkeypatch.setattr(rag, "HttpEmbeddings", lambda settings: provider)
    check_history = agentcore_tasks.TaskRun.check_history
    task = tasks["mine"].id
    with TestClient(app) as owner, TestClient(app) as member:
        login(owner, accounts["lead"])
        login(member, accounts["employee"])
        doc = owner.post("/documents", params={"filename": "制度.md", "scope": "department"},
                         content="报销期限为五天。".encode()).json()["id"]
        assert process_one(worker, provider, MysqlIndex(), document_id=doc)
        link = f"/tasks/{task}/documents/{doc}"
        assert owner.put(link).status_code == 204
        def unlink_before_send(run):
            if run.observations:
                assert run.observations[0][2]["citations"]
                assert owner.delete(link).status_code == 204
            check_history(run)
        monkeypatch.setattr(agentcore_tasks.TaskRun, "check_history", unlink_before_send)
        submitted = member.post("/agent/runs", json={"planner": "agentcore", "question": "报销期限是多少？",
                                                     "task_id": task, "request_id": str(uuid4())})
        assert submitted.status_code == 202
        result = member.get(f"/agent/runs/{submitted.json()['id']}")
        assert result.status_code == 409 and "五天" not in result.text and observations == []


@pytest.mark.parametrize(("role", "total"), [("employee", 1), ("lead", 2), ("admin", 4), ("other", 1)])
def test_model_queries_match_task_api(database, model_tasks, role, total):
    app, _, accounts, *_ = database
    choose, observations = model_tasks
    with TestClient(app) as client:
        user = login(client, accounts[role])
        choose("task_stats", {})
        payload, path, stats = submit_model(client, "统计进度")
        expected = client.get("/tasks/stats").json()
        assert stats["state"] == "completed" and expected["total"] == total
        assert stats["steps"][0]["result"] == observations[-1] == expected
        assert client.post("/agent/runs", json=payload).json()["id"] == stats["id"]
        assert client.post("/agent/runs", json={**payload, "planner": "rules"}).status_code == 409

        choose("my_tasks", {"limit": 1})
        _, _, todo = submit_model(client, "查一项待办")
        if user["employee_id"] is None:
            assert todo["state"] == "failed" and "绑定员工" in todo["error"]
            assert len(observations) == 1
        else:
            expected = client.get("/tasks", params={"assignee_id": user["employee_id"],
                                                    "status": "todo", "limit": 1}).json()
            assert todo["state"] == "completed"
            assert todo["steps"][0]["summary"] == {"arguments": {"limit": 1}}
            assert todo["steps"][0]["result"] == observations[-1] == expected
        with TestClient(app) as outsider:
            login(outsider, accounts["other" if role != "other" else "admin"])
            assert outsider.get(path).status_code == 404


def test_model_rechecks_scope_before_tool_and_on_history_read(database, model_tasks):
    app, _, accounts, tasks, _, employees = database
    choose, observations = model_tasks
    with TestClient(app) as member, TestClient(app) as admin:
        login(member, accounts["employee"])
        login(admin, accounts["admin"])
        choose("my_tasks", {})
        _, previous, first = submit_model(member, "我的待办")
        assert first["steps"][0]["result"][0]["id"] == tasks["mine"].id

        def transfer():
            response = admin.patch(f"/tasks/{tasks['mine'].id}/assignee", json={"assignee_id": employees[2].id})
            assert response.status_code == 200

        choose("task_stats", {}, before_tool=transfer)
        _, _, second = submit_model(member, "统计进度")
        expected = member.get("/tasks/stats").json()
        assert expected["total"] == 0
        assert second["steps"][0]["result"] == observations[-1] == expected
        assert member.get(previous).json()["steps"][0]["result"] == []


def test_model_list_limit_status_archive_and_rule_baseline(database, model_tasks):
    app, _, accounts, _, _, employees = database
    choose, observations = model_tasks
    with TestClient(app) as lead:
        login(lead, accounts["lead"])
        def new_task():
            response = lead.post("/tasks", json={"title": "筛选核对", "assignee_id": employees[0].id})
            assert response.status_code == 201
            return response.json()["id"]

        new_task()
        done, archived = new_task(), new_task()
        assert lead.patch(f"/tasks/{done}/status", json={"status": "done"}).is_success
        assert lead.patch(f"/tasks/{archived}/archive", json={"archived": True}).is_success
        todo = lead.get("/tasks", params={"assignee_id": employees[0].id, "status": "todo"}).json()
        assert len(todo) == 2
        choose("my_tasks", {"limit": 1})
        _, _, run = submit_model(lead, "我的待办")
        assert run["steps"][0]["result"] == observations[-1] == todo[:1]
        choose("task_stats", {})
        _, _, run = submit_model(lead, "统计进度")
        stats = {"total": 4, "todo": 3, "in_progress": 0, "done": 1}
        assert run["steps"][0]["result"] == observations[-1] == lead.get("/tasks/stats").json() == stats
        baseline = lead.post("/agent/runs", json={"question": "统计进度", "request_id": str(uuid4())})
        assert lead.get(f"/agent/runs/{baseline.json()['id']}").json()["steps"][0]["result"] == stats


@pytest.mark.parametrize("stop", ["logout", "cancel"])
def test_model_stops_before_requested_tool(database, model_tasks, stop):
    app, factory, accounts, *_ = database
    choose, observations = model_tasks
    with TestClient(app) as client:
        login(client, accounts["employee"])
        token = client.cookies.get(SESSION_COOKIE)
        payload = agent_request().model_copy(update={"planner": "agentcore"})
        with factory() as session:
            actor = agent.identity.authenticate(session, token, lock=True)[0]
            run_id, _ = agent.reserve(session, actor, payload, app.state.settings)
        path = f"/agent/runs/{run_id}"

        def stop_in_flight():
            url = "/auth/logout" if stop == "logout" else path + "/cancel"
            assert client.post(url).is_success

        choose("my_tasks", {}, before_tool=stop_in_flight)
        asyncio.run(agentcore_tasks.execute(factory, app.state.settings, token, run_id, payload.question))
        if stop == "logout":
            assert client.get(path).status_code == 401
            login(client, accounts["employee"])
        result = client.get(path).json()
        assert result["state"] == ("failed" if stop == "logout" else "cancelled")
        assert result["steps"] == observations == []


def test_changed_history_is_not_resent_to_model(database, model_tasks, monkeypatch):
    app, _, accounts, tasks, _, employees = database
    with TestClient(app) as member, TestClient(app) as admin:
        login(member, accounts["employee"])
        login(admin, accounts["admin"])
        calls = []

        async def complete(self, messages, tools, *, remaining_seconds):
            calls.append(len(messages))
            if len(calls) == 1:
                return (ToolCall("first", "my_tasks", {}),)
            assert json.loads(messages[-1]["content"])[0]["id"] == tasks["mine"].id
            response = admin.patch(f"/tasks/{tasks['mine'].id}/assignee", json={"assignee_id": employees[2].id})
            assert response.is_success
            return (ToolCall("second", "task_stats", {}),)

        monkeypatch.setattr(agentcore_tasks.ChatCompletionsAdapter, "complete", complete)
        _, _, run = submit_model(member, "核对待办和统计")
        assert run["state"] == "partial" and calls == [1, 3]
        assert [step["tool"] for step in run["steps"]] == ["my_tasks", "task_stats"]
        assert run["steps"][0]["result"] == [] and run["steps"][1]["result"]["total"] == 0


@pytest.mark.parametrize('failure', ['failed', 'timeout', 'cancelled'])
def test_execution_failure_timeout_cancel(database, monkeypatch, failure):
    app, factory, accounts, _, _, _ = database
    app.state.database.factory = factory
    with TestClient(app) as client:
        login(client, accounts['employee'])
        token = client.cookies.get(SESSION_COOKIE)
        with factory() as session:
            actor = agent.identity.authenticate(session, token, lock=True)[0]
            run_id, _ = agent.reserve(session, actor, agent_request())
        def tool(*args):
            if failure == 'failed':
                raise RuntimeError('secret upstream body')
            if failure == 'timeout':
                monkeypatch.setattr(agent, 'monotonic', lambda: 100000000000)
            if failure == 'cancelled':
                session, actor = args[2], args[3]
                agent.cancel(session, actor, run_id)
            return []
        monkeypatch.setattr(agent.agent_tools, 'invoke', tool)
        agent.execute(factory, app.state.settings, token, run_id, '待办')
        response = client.get(f'/agent/runs/{run_id}')
        assert response.json()['state'] == failure
        assert 'secret' not in response.text
