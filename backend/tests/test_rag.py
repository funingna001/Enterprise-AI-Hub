from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4
import pytest
from pydantic import ValidationError

from app.schemas.rag import Question
from app.services.rag_chat import select_quotes
from app.services.rag_retrieval import extract, ranked_chunks
from app.services.authorization import Actor


@pytest.mark.parametrize("question", [" ", "x" * 1001])
def test_question_bounds(question):
    with pytest.raises(ValidationError):
        Question(question=question, request_id=uuid4())


def test_retrieval_score_limit_ties_and_budget():
    session = MagicMock()
    session.execute.return_value = [(3, "低分", [-1, 0]), (2, "第二段。", [1, 0]), (1, "首段。", [1, 0])]
    config = SimpleNamespace(rag_top_k=2, rag_context_chars=6, rag_min_score=0.55)
    provider = SimpleNamespace(model="test", dimension=2)
    assert ranked_chunks(session, Actor(1, 1, "org_admin"), None, provider, [1, 0], config) == {1: "首段。"}


def test_default_answer_uses_quote_offsets_and_abstains():
    context = {1: "# 标题\n报销期限为五天。\n请提交收据。"}
    spans = extract("报销期限多少天？", context)
    key, start, end = spans[0]
    assert context[key][start:end] == "报销期限为五天。"
    assert extract("天气如何？", context) == []


@pytest.mark.parametrize("item", [
    {"chunk_id": 8, "quote": "正文"}, {"chunk_id": 1, "quote": "编造"},
    {"chunk_id": True, "quote": "正文"}, {"chunk_id": 1, "quote": ""},
])
def test_model_cannot_invent_source_or_quote(item):
    with pytest.raises(ValueError):
        select_quotes({"quotes": [item]}, {1: "正文"})


def test_model_can_abstain_or_return_a_verified_span():
    assert select_quotes({"quotes": []}, {7: "正文"}) == []
    assert select_quotes({"quotes": [{"chunk_id": 7, "quote": "正文"}]}, {7: "正文"}) == [[7, 0, 2]]

def test_chat_contract_and_usage(monkeypatch):
    import json
    from contextlib import nullcontext
    from app.core.config import Settings
    from app.services import rag_chat

    settings = Settings(_env_file=None, rag_chat_url="http://127.0.0.1:11434/v1/chat/completions",
                        rag_chat_model="test-chat")
    payload = {"model": "test-chat", "usage": {"prompt_tokens": 4, "completion_tokens": 2},
               "choices": [{"message": {"content": json.dumps({"quotes": [{"chunk_id": 1, "quote": "期限为五天。"}]})}}]}
    opener = MagicMock()
    opener.open.return_value = nullcontext(SimpleNamespace(read=lambda size: json.dumps(payload).encode()))
    monkeypatch.setattr(rag_chat, "build_opener", lambda *args: opener)
    usage = {}
    assert rag_chat.generate(settings, "期限？", {1: "期限为五天。"}, usage) == [[1, 0, 6]]
    assert usage == {"prompt_tokens": 4, "completion_tokens": 2}
    request = opener.open.call_args.args[0]
    sent = json.loads(request.data)
    assert "tools" not in sent and sent["messages"][0]["role"] == "system"


@pytest.mark.parametrize("failure", ["timeout", "unavailable", "malformed"])
def test_chat_failure_is_sanitized(monkeypatch, failure):
    from contextlib import nullcontext
    from urllib.error import URLError
    from app.core.config import Settings
    from app.services import rag_chat
    from app.services.document_index import ModelTimeout, ProcessingError

    settings = Settings(_env_file=None, rag_chat_url="http://127.0.0.1:11434/v1/chat/completions",
                        rag_chat_model="test-chat")
    opener = MagicMock()
    opener.open.side_effect = {"timeout": TimeoutError("private"), "unavailable": URLError("private")}.get(failure)
    opener.open.return_value = nullcontext(SimpleNamespace(read=lambda size: b"private invalid payload"))
    monkeypatch.setattr(rag_chat, "build_opener", lambda *args: opener)
    with pytest.raises(ModelTimeout if failure == "timeout" else ProcessingError) as caught:
        rag_chat.generate(settings, "期限？", {1: "期限为五天。"}, {})
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("age, message", [(0, "正在处理"), (4, "上次请求未完成")])
def test_duplicate_running_request_can_be_retried_without_model_call(age, message):
    from datetime import timedelta
    from fastapi import HTTPException
    from app.core.security import utc_now
    from app.services.rag import replay

    record = SimpleNamespace(fingerprint="same", state="running", started_at=utc_now() - timedelta(minutes=age))
    with pytest.raises(HTTPException, match=message) as caught:
        replay(MagicMock(), Actor(1, 1, "org_admin"), SimpleNamespace(task_id=None), record, "same")
    assert caught.value.status_code == 409
