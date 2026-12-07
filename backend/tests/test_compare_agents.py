import json

import httpx
import pytest

from scripts import compare_agents


def test_prepare_failure_preserves_each_denominator(monkeypatch, tmp_path):
    def unavailable(stack):
        raise ConnectionError

    monkeypatch.setattr(compare_agents.business, "prepare", unavailable)
    folder, summary = compare_agents.compare(tmp_path)
    for group, denominator in (("readonly", 2), ("write", 4)):
        for row in summary[group].values():
            assert row["applicable"] == row["not_executed"] == denominator
            assert row["failed"] == row["executed"] == 0
            assert sum(row["not_executed_reasons"].values()) == denominator
            assert row["arguments"] == row["sequence"] == {"numerator": 0, "denominator": denominator}
    assert json.loads((folder / "comparison.json").read_bytes()) == summary


@pytest.mark.mysql
def test_paired_http_traces_and_offline_scores(test_database_settings, monkeypatch, tmp_path):
    # 仅替换模型 HTTP 响应；两种规划器仍经 Hub 正常入口访问同一登录会话、工具和数据。
    monkeypatch.setenv("RAG_CHAT_URL", "http://fixture.invalid/chat")
    monkeypatch.setenv("RAG_CHAT_MODEL", "fixture")
    monkeypatch.setenv("RAG_CHAT_KEY", "fixture")

    async def reply(transport, request):
        messages = json.loads(request.content)["messages"]
        if messages[-1]["role"] == "tool":
            message, reason, usage = {"content": "已统计"}, "stop", {}
        else:
            stats = "统计" in messages[0]["content"]
            call = {"name": "task_stats" if stats else "my_tasks", "arguments": "{}" if stats else '{"limit":0}'}
            message = {"tool_calls": [{"id": "c1", "type": "function", "function": call}]}
            reason, usage = "tool_calls", {"usage": {"prompt_tokens": 11, "completion_tokens": 3}}
        return httpx.Response(200, json={**usage, "choices": [
            {"finish_reason": reason, "message": {"role": "assistant", **message}}]})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reply)
    folder, summary = compare_agents.compare(tmp_path)
    assert summary["readonly"]["rules"]["passed"] == 2
    assert summary["write"]["proposals"]["passed"] == 4
    model = summary["readonly"]["agentcore"]
    assert (model["passed"], model["failed"], model["not_executed"]) == (1, 1, 0)
    assert model["sequence"] == {"numerator": 2, "denominator": 2}
    assert model["arguments"] == {"numerator": 1, "denominator": 2}
    stats, todos = json.loads((folder / "agentcore-run.json").read_bytes())["cases"]
    assert stats["model_rounds"][0]["usage"] == {"prompt_tokens": 11, "completion_tokens": 3}
    assert stats["model_rounds"][1]["usage"] is None
    assert todos["calls"] == [{"name": "my_tasks", "arguments": {"limit": 0}}]
    assert todos["steps"] == []

    async def model_error(transport, request):
        return httpx.Response(503)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", model_error)
    case = json.loads((folder / "readonly-dataset.json").read_bytes())["cases"][0]
    _, failed = compare_agents.paired(case, compare_agents.Settings())
    assert failed["status"] == "executed" and failed["state"]["run_state"] == "failed"
    assert failed["model_rounds"][0]["error"] == "ModelError"
    assert failed["model_rounds"][0]["usage"] is None
