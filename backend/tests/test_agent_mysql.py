from uuid import uuid4
from fastapi.testclient import TestClient
import pytest
from app.core.security import SESSION_COOKIE
from app.services import agent
from test_identity_mysql import database, login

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
