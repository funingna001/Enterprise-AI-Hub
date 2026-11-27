"""Stage nine fixed, local-model experiment. Run explicitly against TEST_DB_*."""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import SESSION_COOKIE
from app.services import identity
from app.services.document_index import HttpEmbeddings, MysqlIndex, NoRedirect, validate_vectors
from app.services.document_worker import process_one
from app.services.rag_retrieval import extract, materialize, ranked_chunks, sources_query, terms
from scripts.evaluate_agent import run_agent_cases
from scripts.evaluate_rag import evaluation_workspace, login

HERE = Path(__file__).resolve().parent
DATA = HERE / "stage9_cases.json"


class MeteredEmbeddings(HttpEmbeddings):
    def __init__(self, settings):
        super().__init__(settings)
        if not self.url or self.url.host not in {"localhost", "127.0.0.1", "[::1]", "::1"}:
            raise ValueError("阶段九实验需要本机回环地址的 Embedding 服务")
        self.tokens = []

    def embed(self, texts):
        rows = super().embed(texts)
        self.tokens.append(self.last_tokens)
        return rows


def usage(tokens, rate):
    total = sum(tokens) if None not in tokens else None
    cny = round(total * rate / 1_000_000, 8) if total is not None and rate is not None else None
    return {"calls": len(tokens), "tokens": total, "estimated_cny": cny}


def ollama_digest(provider):
    # Other compatible local embedding servers may not expose the Ollama tags API.
    url = urlsplit(str(provider.url))
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(f"{url.scheme}://{url.netloc}/api/tags", timeout=3) as response:
            models = json.loads(response.read(1024 * 1024))["models"]
        return next((m.get("digest") for m in models if m.get("name") == provider.model), None)
    except (URLError, OSError, KeyError, TypeError, ValueError):
        return None


def lexical(session, actor, question, settings):
    keys = terms(question)
    scored = []
    for row in session.execute(sources_query(actor)).mappings():
        count = len(keys & terms(row["text"]))
        if count:
            scored.append((count, row["chunk_id"], row["text"]))
    scored.sort(key=lambda row: (-row[0], row[1]))
    context = {}
    remaining = settings.rag_context_chars
    for _, chunk, body in scored[:settings.rag_top_k]:
        if len(body) <= remaining:
            context[chunk] = body
            remaining -= len(body)
    return context


def ask(session, actor, case, mode, provider, settings):
    question = case["question"]
    if mode == "cosine":
        vectors = provider.embed([question])
        validate_vectors(vectors, 1, provider.dimension)
        context = ranked_chunks(session, actor, None, provider, vectors[0], settings)
    elif mode == "lexical":
        context = lexical(session, actor, question, settings)
    else:
        context = {}
    return context, materialize(session, actor, None, extract(question, context))


def evaluate(factory, reader, mode, dataset, provider, settings, rate):
    rows = []
    query_offset = len(provider.tokens)
    for case in dataset["cases"]:
        with factory() as session:
            actor, _ = identity.authenticate(session, reader.cookies.get(SESSION_COOKIE))
            visible = {r["chunk_id"]: dict(r) for r in session.execute(sources_query(actor)).mappings()}
            started = perf_counter()
            context, result = ask(session, actor, case, mode, provider, settings)
            elapsed = round((perf_counter() - started) * 1000, 2)
        expected = case["doc"]
        valid = []
        for item in result.citations:
            path = f"/documents/{item.document_id}/versions/{item.version}/chunks/{item.ordinal}"
            source = reader.get(path)
            original = dataset["documents"][item.name].splitlines()[item.line_start-1:item.line_end]
            valid.append(source.is_success and item.text in source.json()["text"] and item.text in "\n".join(original)
                         and item.text in result.answer and item.chunk_id in context and item.name == expected
                         and case.get("reference", "") in item.text)
        retrieved = [{"document": visible[key]["name"], "ordinal": visible[key]["ordinal"]} for key in context]
        hit = any(visible[key]["name"] == expected and case["reference"] in body
                  for key, body in context.items()) if expected else None
        good_answer = (result.status == "answered" and case["reference"] in result.answer if expected
                       else result.status == "insufficient" and not result.citations)
        rows.append({"question": case["question"], "answer": result.answer, "status": result.status,
                     "answer_correct": good_answer, "retrieved": retrieved, "hit": hit, "ms": elapsed,
                     "citations": [{"document": item.name, "ordinal": item.ordinal,
                                     "lines": [item.line_start, item.line_end], "text": item.text}
                                    for item in result.citations],
                     "citation_correct": bool(valid) and all(valid) if expected else None})
    positives = [r for r in rows if r["hit"] is not None]
    return {"retrieval": mode, "answer_model": "extract-v1", "query_usage": usage(provider.tokens[query_offset:], rate),
            "summary": {"correct": sum(r["answer_correct"] for r in rows), "total": len(rows),
                        "positive": len(positives), "hit": sum(r["hit"] for r in positives),
                        "cited_correctly": sum(r["citation_correct"] for r in positives),
                        "median_ms": round(median([r["ms"] for r in rows]), 2)}, "cases": rows}


def experiment(dataset, chunk_size, modes, rate):
    with evaluation_workspace() as (app, factory, users), TestClient(app) as reader, TestClient(app) as other:
        settings = app.state.settings
        provider = MeteredEmbeddings(settings)
        login(reader, users[0])
        login(other, users[1])
        chunks = 0
        for name, document in dataset["documents"].items():
            client = other if name == "仅审批人.md" else reader
            response = client.post("/documents", params={"filename": name}, content=document.encode())
            response.raise_for_status()
            doc_id = response.json()["id"]
            process_one(factory, provider, MysqlIndex(), document_id=doc_id, chunk_chars=chunk_size)
            status = client.get(f"/documents/{doc_id}").json()["versions"][0]["state"]
            if status != "ready":
                raise RuntimeError(f"{name} 索引状态为 {status}")
        with factory() as session:
            # Include the restricted corpus in preparation costs, and count only the fixture versions.
            for client in (reader, other):
                actor, _ = identity.authenticate(session, client.cookies.get(SESSION_COOKIE))
                chunks += len(session.execute(sources_query(actor)).all())
            mysql = session.scalar(text("SELECT VERSION()"))
            revision = session.scalar(text("SELECT version_num FROM alembic_version"))
        params = {"embedding": provider.model, "model_digest": ollama_digest(provider),
                  "dimension": provider.dimension, "top_k": settings.rag_top_k,
                  "context_chars": settings.rag_context_chars, "cosine_min_score": settings.rag_min_score,
                  "chunk_chars": chunk_size, "indexed_chunks": chunks, "index_usage": usage(provider.tokens, rate),
                  "mysql_version": mysql, "schema_revision": revision}
        return {"configuration": params, "runs": [
            evaluate(factory, reader, mode, dataset, provider, settings, rate) for mode in modes]}


def file_digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--embedding-cny-per-million", type=float, help="已知的每百万 token 人民币单价")
    args = parser.parse_args()
    rate = args.embedding_cny_per_million
    if rate is not None and not 0 <= rate < float("inf"):
        parser.error("单价须为有限非负数")
    dataset = json.loads(DATA.read_text(encoding="utf-8"))
    backend = HERE.parent
    files = [*sorted((backend / "app").rglob("*.py")), *sorted(HERE.glob("evaluate*.py")), DATA]
    digest = hashlib.sha256()
    for path in files:
        digest.update(f"{path.relative_to(backend).as_posix()} {file_digest(path)}\n".encode())
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=backend, capture_output=True, text=True, check=True)
    report = {"utc": datetime.now(timezone.utc).isoformat(), "git_base": revision.stdout.strip(),
              "source_sha256": digest.hexdigest(), "dataset_sha256": file_digest(DATA),
              "working_directory": "backend", "command_argv": [sys.executable, *sys.orig_argv[1:]],
              "python": platform.python_version(), "platform": platform.platform(),
              "packages": {name: version(name) for name in ("fastapi", "sqlalchemy", "httpx", "pymysql")},
              "cny_per_million_embedding_tokens": rate,
              "rag": [experiment(dataset, 1000, ["no_context", "lexical", "cosine"], rate),
                      experiment(dataset, 64, ["cosine"], rate)], "agent": run_agent_cases()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"实验记录已写入 {args.output}")
    return int(report["agent"]["passed"] != report["agent"]["total"])


if __name__ == "__main__":
    raise SystemExit(main())
