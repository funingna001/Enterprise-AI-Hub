"""Run fixed quality cases against the configured models, with a rolled-back TEST_DB_* corpus."""
import json
import secrets
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.db.dependencies import get_session
from app.db.testing import create_test_database_engine
from app.main import create_app
from app.models import Organization, UserAccount
from app.services import rag
from app.services.document_index import HttpEmbeddings, MysqlIndex
from app.services.document_worker import process_one

DATA = Path(__file__).with_name("rag_cases.json")


@contextmanager
def evaluation_workspace():
    engine = create_test_database_engine()
    try:
        with engine.connect() as connection, connection.begin() as outer:
            factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
            try:
                credentials = []
                with factory.begin() as session:
                    for _ in range(2):
                        tag, password = uuid4().hex, secrets.token_urlsafe(24)
                        org = Organization(slug=tag, name="RAG 验收组织")
                        session.add(org)
                        session.flush()
                        session.add(UserAccount(username=tag, role="org_admin", organization_id=org.id,
                                                password_hash=hash_password(password), active=True))
                        credentials.append(dict(username=tag, password=password))
                app = create_app()
                def scoped_session():
                    with factory() as session:
                        yield session
                app.dependency_overrides[get_session] = scoped_session
                yield app, factory, credentials
            finally:
                outer.rollback()
    finally:
        engine.dispose()


def login(client, credentials):
    response = client.post("/auth/login", json=credentials)
    response.raise_for_status()
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def run():
    dataset = json.loads(DATA.read_text(encoding="utf-8"))
    with evaluation_workspace() as (app, factory, credentials), TestClient(app) as reader, TestClient(app) as other:
        settings = app.state.settings
        provider = HttpEmbeddings(settings)
        login(reader, credentials[0])
        login(other, credentials[1])
        docs = {}
        for name, body in dataset["documents"].items():
            client = other if name == "仅审批人.md" else reader
            response = client.post("/documents", params={"filename": name}, content=body.encode())
            response.raise_for_status()
            doc_id = docs[name] = response.json()["id"]
            process_one(factory, provider, MysqlIndex(), document_id=doc_id)
            state = client.get(f"/documents/{doc_id}").json()["versions"][0]
            if state["state"] != "ready":
                raise RuntimeError(f"评测文档处理失败：{state['error']}")

        rows = []
        rank = rag.ranked_chunks
        for case in dataset["cases"]:
            retrieved = []
            def observe(*args):
                context = rank(*args)
                retrieved.extend(context)
                return context
            with patch.object(rag, "ranked_chunks", observe):
                start = perf_counter()
                response = reader.post("/rag/questions", json={"request_id": str(uuid4()), "question": case["question"]})
                elapsed = round((perf_counter() - start) * 1000)
            response.raise_for_status()
            result = response.json()
            citations = result["citations"]
            checks = []
            for item in citations:
                path = f"/documents/{item['document_id']}/versions/{item['version']}/chunks/{item['ordinal']}"
                source = reader.get(path)
                checks.append(source.status_code == 200 and item["chunk_id"] in retrieved
                              and item["text"] in source.json()["text"] and item["text"] in result["answer"])
            row = {"question": case["question"], "ms": elapsed, "retrieved": len(retrieved), "status": result["status"]}
            if case["doc"]:
                expected = reader.get(f"/documents/{docs[case['doc']]}/versions/1/chunks/{case['ordinal']}")
                expected.raise_for_status()
                key = expected.json()["chunk_id"]
                row.update(hit=key in retrieved, grounded=case["reference"] in result["answer"] and all(checks) and bool(checks),
                           cited=all(checks) and any(c["chunk_id"] == key for c in citations))
            else:
                row["abstained"] = result["status"] == "insufficient" and not citations
            rows.append(row)
        report = {"embedding": provider.model, "dimension": provider.dimension,
                  "answer_model": settings.rag_chat_model or "extract-v1", "top_k": settings.rag_top_k,
                  "min_score": settings.rag_min_score, "context_chars": settings.rag_context_chars, "cases": rows}
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
