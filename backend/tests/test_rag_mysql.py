from contextlib import contextmanager
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.migrations import migration_config, MigrationSafetyError
from app.models import RagRequest
from app.services import rag, rag_retrieval
from app.services.document_index import ModelTimeout, MysqlIndex, ProcessingError
from app.services.document_worker import process_one
from scripts.operations import database_report
from test_documents_mysql import TestVectors
from test_identity_mysql import database, login

pytestmark = pytest.mark.mysql


@pytest.fixture
def worker(database):
    _, factory, *_ = database

    class Worker:
        @staticmethod
        @contextmanager
        def begin():
            with factory() as session, session.begin():
                yield session

    return Worker


def test_rag_lifecycle(database, monkeypatch, worker):
    app, factory, accounts, tasks, _, _ = database
    task = tasks["mine"].id
    provider = TestVectors()
    provider.last_tokens = 13
    provider.embed = Mock(wraps=provider.embed)
    monkeypatch.setattr(rag, "HttpEmbeddings", lambda settings: provider)
    app.state.settings.rag_chat_model = ""
    app.state.settings.rag_chat_url = None

    with TestClient(app) as owner, TestClient(app) as member, TestClient(app) as external:
        assert owner.get("/ready").json() == {"status": "ready"}
        with factory() as session:
            before = database_report(session)["rag_usage"]
        login(owner, accounts["lead"])
        login(member, accounts["employee"])
        login(external, accounts["other"])
        upload = owner.post("/documents", params={"filename": "制度.md", "scope": "department"},
                            content="报销期限为五天。".encode())
        assert upload.status_code == 201
        doc = upload.json()["id"]
        path = f"/tasks/{task}/documents"
        link = f"{path}/{doc}"
        assert process_one(worker, provider, MysqlIndex(), document_id=doc)
        payload = {"question": "报销期限是多少？", "request_id": str(uuid4()), "task_id": task}
        def ask(client=member, **changes):
            return client.post("/rag/questions", json={**payload, **changes})
        assert ask(request_id=str(uuid4())).json()["status"] == "insufficient"
        assert member.put(link).status_code == 403
        assert owner.put(link).status_code == owner.put(link).status_code == 204
        assert [item["id"] for item in member.get(path).json()] == [doc]
        assert external.get(path).status_code == ask(external).status_code == 404
        answered = ask()
        assert answered.status_code == 200, answered.text
        assert "五天" in answered.json()["answer"] and answered.headers["cache-control"] == "no-store"
        calls = provider.embed.call_count
        assert ask().json() == answered.json() and provider.embed.call_count == calls
        assert ask(question="另一个问题").status_code == 409
        source = f"/documents/{doc}/versions/1/chunks/1"
        assert member.get(source).json()["text"] == answered.json()["citations"][0]["text"]
        assert external.get(source).status_code == 404
        assert ask(external, task_id=None, request_id=str(uuid4())).json()["status"] == "insufficient"
        revision = ScriptDirectory.from_config(migration_config()).get_revision("0005_rag").module
        with worker.begin() as session, patch.object(revision, "op", Mock()) as operations:
            operations.get_bind.return_value = session.connection()
            with pytest.raises(MigrationSafetyError, match="有损回退"):
                revision.downgrade()
            operations.drop_table.assert_not_called()
            receipt = session.scalar(select(RagRequest).where(RagRequest.request_id == payload["request_id"]))
            assert receipt.usage["retrieved_chunks"] == 1 and receipt.elapsed_ms >= 0
            def embedding_total(rows):
                return sum((row["embedding_tokens"] or 0) for row in rows)
            assert embedding_total(database_report(session)["rag_usage"]) == embedding_total(before) + 13

        for error, status in [(ModelTimeout("模拟超时"), 504), (ProcessingError("模拟失败"), 503)]:
            provider.embed.side_effect = error
            assert ask(request_id=str(uuid4())).status_code == status
        provider.embed.side_effect = None
        # Change permissions while the external embedding request is in flight.
        def revoke(texts):
            assert owner.patch(f"/documents/{doc}", json={"scope": "private"}).status_code == 200
            return [[1, 0]]
        provider.embed.side_effect = revoke
        assert ask(request_id=str(uuid4())).json()["status"] == "insufficient"
        provider.embed.side_effect = None
        assert member.get(path).json() == [] and member.get(source).status_code == 404
        assert ask().status_code == 409
        assert owner.patch(f"/documents/{doc}", json={"scope": "department"}).status_code == 200
        assert owner.post(f"/documents/{doc}/versions", params={"filename": "制度.md"},
                          content="报销期限为三天。".encode()).status_code == 201
        assert process_one(worker, provider, MysqlIndex(), document_id=doc)
        assert member.get(source).status_code == 404 and ask().status_code == 409
        assert "三天" in ask(request_id=str(uuid4())).json()["answer"]
        def unlink_after_selection(question, context):
            # 在已选出证据、尚未返回答案的时刻解除关联，模拟等待期间任务范围变化。
            spans = rag_retrieval.extract(question, context)
            assert spans
            assert owner.delete(link).status_code == 204
            return spans

        with patch.object(rag, "extract", side_effect=unlink_after_selection):
            interrupted = ask(request_id=str(uuid4()))
        assert interrupted.status_code == 409 and "citations" not in interrupted.json()
        # 来源地址按文档权限和版本读取；仅解除任务关联时，本部门仍可打开当前版本。
        current_source = source.replace("versions/1", "versions/2")
        assert member.get(current_source).json()["text"] == "报销期限为三天。"
        assert ask(request_id=str(uuid4())).json()["status"] == "insufficient"
        assert owner.delete(f"/documents/{doc}").status_code == 204
        assert member.get(current_source).status_code == 404


def test_scope_limits_candidates_before_top_one(database, monkeypatch, worker):
    app, _, accounts, tasks, _, _ = database
    task_id = tasks["mine"].id
    question = "报销期限是多少？"
    five, three, seven = ("报销期限为五天。", "报销期限为三天。", "报销期限为七天。")
    # 问题沿第一坐标轴：五天的余弦为 4/5，两个干扰片段均为 1。
    vectors = {question: [1, 0], five: [4, 3], three: [1, 0], seven: [1, 0]}
    provider = TestVectors()
    provider.embed = Mock(side_effect=lambda texts: [vectors[text] for text in texts])
    monkeypatch.setattr(rag, "HttpEmbeddings", lambda settings: provider)
    app.state.settings.rag_top_k = 1
    app.state.settings.rag_min_score = 0.55
    app.state.settings.rag_chat_model = ""
    app.state.settings.rag_chat_url = None

    ranked_inputs = []
    rank = rag_retrieval.rank

    def observe_rank(rows, *args, **kwargs):
        # SQL 结果只可消费一次：记录送入排序的正文后，将同一批行交给真实实现。
        candidates = list(rows)
        ranked_inputs.append({body for _, body, _ in candidates})
        return rank(candidates, *args, **kwargs)

    monkeypatch.setattr(rag_retrieval, "rank", observe_rank)

    def publish(client, body):
        response = client.post("/documents", params={"filename": "报销.md", "scope": "organization"},
                               content=body.encode())
        assert response.status_code == 201, response.text
        doc_id = response.json()["id"]
        assert process_one(worker, provider, MysqlIndex(), document_id=doc_id)
        return doc_id

    def check_answer(client, candidates, doc_id, expected_text, task=None):
        ranked_inputs.clear()
        response = client.post("/rag/questions", json={
            "question": question, "request_id": str(uuid4()), "task_id": task,
        })
        assert response.status_code == 200, response.text
        assert ranked_inputs == [candidates]
        answer = response.json()
        assert answer["status"] == "answered" and expected_text in answer["answer"]
        citation, = answer["citations"]
        assert (citation["document_id"], citation["version"], citation["ordinal"]) == (doc_id, 1, 1)
        source = client.get(f"/documents/{doc_id}/versions/1/chunks/1")
        assert source.status_code == 200
        assert source.json()["text"] == citation["text"] == expected_text

    with TestClient(app) as lead, TestClient(app) as member, TestClient(app) as external:
        login(lead, accounts["lead"])
        login(member, accounts["employee"])
        login(external, accounts["other"])
        linked_doc = publish(lead, five)
        other_doc = publish(external, three)
        check_answer(member, {five}, linked_doc, five)
        check_answer(external, {three}, other_doc, three)

        unlinked_doc = publish(lead, seven)
        assert lead.put(f"/tasks/{task_id}/documents/{linked_doc}").status_code == 204
        check_answer(member, {five, seven}, unlinked_doc, seven)
        check_answer(member, {five}, linked_doc, five, task=task_id)
