"""任务 09：在可回滚的独立 MySQL 测试库比较 BM25 与本机真实向量。"""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from agenteval.cli import MeteredEmbeddings
from agenteval.dataset import load_dataset_bytes
from agenteval.runner import TargetError, run_cases
from agenteval.scoring import score
from deeprag import split_document
from deeprag.embeddings import ModelTimeout, ProcessingError, validate_vectors
from deeprag.retrieval import excerpt_context, extract, rank, rank_bm25

from app.core.security import SESSION_COOKIE
from app.models import Chunk, Document, Version
from app.services.identity import authenticate
from app.services.rag_retrieval import materialize, sources_query
from scripts.evaluate_rag import evaluation_workspace, login
from scripts.evaluate_suite import file_digest, ollama_digest


DATA = Path(__file__).with_name("retrieval_09_cases.json")
CHUNK_CHARS, TOP_K, CONTEXT_CHARS = 1000, 3, 4000
COSINE_MIN_SCORE = 0.55


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def prepare_corpus(factory, clients, dataset):
    """仅在实验外层事务内发布已切分的文本，让两组共用同一组片段编号。"""
    chunks = {}
    source_urls = {}
    for path, body in dataset["documents"].items():
        client = clients[dataset["owners"][path]]
        response = client.post("/documents", params={"filename": path, "scope": "organization"}, content=body.encode())
        response.raise_for_status()
        doc_id = response.json()["id"]
        with factory.begin() as session:
            doc = session.get(Document, doc_id)
            version = session.scalar(select(Version).where(Version.document_id == doc_id, Version.number == 1))
            # 这里只准备已发布的实验夹具。先生成正文，再单独测量向量准备成本，
            # 向量服务离线时也能在真实权限查询下完成 BM25。
            for ordinal, piece in enumerate(split_document(version.original, path, CHUNK_CHARS), 1):
                chunk = Chunk(version_id=version.id, ordinal=ordinal, **piece)
                session.add(chunk)
                session.flush()
                chunks[chunk.id] = piece["body"]
            version.state, version.progress, doc.active_number = "ready", 100, version.number
            source_urls[path] = f"/documents/{doc_id}/versions/{version.number}/chunks/1"
    return chunks, source_urls


def visible_sources(session, client):
    actor, _ = authenticate(session, client.cookies.get(SESSION_COOKIE))
    rows = session.execute(sources_query(actor).order_by(Chunk.id)).mappings()
    return actor, {row["chunk_id"]: row for row in rows}


def check_permissions(factory, clients, dataset, source_urls):
    probe = dataset["permission_probe"]
    scopes = {}
    for role, client in clients.items():
        with factory() as session:
            _, visible = visible_sources(session, client)
        paths = sorted({row["name"] for row in visible.values()})
        expected = sorted(path for path, owner in dataset["owners"].items() if owner == role)
        status = client.get(source_urls[probe]).status_code
        if paths != expected or status != (200 if role == dataset["owners"][probe] else 404):
            raise ValueError(f"{role} 的可见候选或来源访问与题集不符")
        scopes[role] = dict(paths=paths, chunks=len(visible), probe_http=status)
    return scopes


def prepare_vectors(settings, chunks):
    url = settings.embedding_url
    info = dict(model=settings.embedding_model or None, dimension=settings.embedding_dimension or None,
                model_digest=None, index_usage=dict(calls=0, tokens=0), status="unavailable")
    if not url or url.host not in {"localhost", "127.0.0.1", "[::1]", "::1"} or not info["model"] or not info["dimension"]:
        info["reason"] = "local_model_not_configured"
        return None, {}, info
    key = settings.embedding_key
    provider = MeteredEmbeddings(url, info["model"], info["dimension"], key.get_secret_value() if key else None)
    info["model_digest"] = ollama_digest(provider)
    provider.reset_usage()
    vectors = {}
    ids = list(chunks)
    try:
        for offset in range(0, len(ids), 16):
            batch = ids[offset:offset + 16]
            values = provider.embed([chunks[i] for i in batch])
            validate_vectors(values, len(batch), provider.dimension)
            vectors.update(zip(batch, values, strict=True))
    except ProcessingError as error:
        info["reason"] = "timeout" if isinstance(error, ModelTimeout) else "embedding_error"
        return None, {}, info
    finally:
        info["index_usage"] = provider.usage()
    info["status"] = "ready"
    return provider, vectors, info


def passage(row, body, start=0):
    # 数据库来源坐标指向整个片段；评分器需要的是摘录在原文中的闭区间。
    first = row["line_start"] + row["text"].count("\n", 0, start)
    return dict(path=row["name"], section=row["section"], text=body,
                line_start=first, line_end=first + body.count("\n"))


def query(factory, client, question, method, provider, vectors):
    usage = dict(calls=0, tokens=0)
    with factory() as session:
        actor, visible = visible_sources(session, client)
        if method == "bm25":
            ranked = rank_bm25(((i, r["text"]) for i, r in visible.items()), question, TOP_K)
        else:
            if provider is None:
                raise TargetError("index_error", usage)
            provider.reset_usage()
            try:
                query_vectors = provider.embed([question])
                validate_vectors(query_vectors, 1, provider.dimension)
                # 先按登录身份取片段，再读取其向量，两个策略才有完全相同的候选范围。
                ranked = rank(((i, r["text"], vectors[i]) for i, r in visible.items()),
                              query_vectors[0], provider.dimension, TOP_K, COSINE_MIN_SCORE)
            except ProcessingError as error:
                code = "timeout" if isinstance(error, ModelTimeout) else "embedding_error"
                raise TargetError(code, provider.usage()) from None
            usage = provider.usage()
        context = excerpt_context(ranked, CONTEXT_CHARS)
        spans = extract(question, context)
        answer = materialize(session, actor, None, spans)
        candidates = [dict(rank=order, score=value, **passage(visible[i], context[i]))
                      for order, (value, i, _) in enumerate((r for r in ranked if r[1] in context), 1)]
        citations = []
        for source, (i, start, _) in zip(answer.citations, spans, strict=True):
            response = client.get(f"/documents/{source.document_id}/versions/{source.version}/chunks/{source.ordinal}")
            response.raise_for_status()
            if response.json()["text"] != visible[i]["text"]:
                raise ValueError("引用重新打开后正文已变化")
            citations.append(passage(visible[i], source.text, start))
    return dict(status=answer.status, answer=answer.answer, candidates=candidates, citations=citations, usage=usage)


def compare(archive):
    raw = DATA.read_bytes()
    dataset, fingerprint = load_dataset_bytes(raw)
    (archive / "dataset.json").write_bytes(raw)
    manifest = dict(dataset_sha256=fingerprint, permission_probe=dataset["permission_probe"], runs={})
    with evaluation_workspace() as (app, factory, users), TestClient(app) as reader, TestClient(app) as buyer:
        clients = dict(reader=reader, buyer=buyer)
        for client, credentials in zip(clients.values(), users, strict=True):
            login(client, credentials)
        chunks, source_urls = prepare_corpus(factory, clients, dataset)
        manifest["scope_checks"] = check_permissions(factory, clients, dataset, source_urls)
        with factory() as session:
            manifest["mysql_version"] = session.scalar(text("SELECT VERSION()"))
            manifest["schema_revision"] = session.scalar(text("SELECT version_num FROM alembic_version"))
        provider, vectors, model_info = prepare_vectors(app.state.settings, chunks)
        manifest["embedding_preparation"] = model_info
        for method in ("bm25", "cosine"):
            config = dict(target="hub.sources_query", retrieval=method, top_k=TOP_K, chunk_chars=CHUNK_CHARS,
                          context_chars=CONTEXT_CHARS, answer_model="extract-v1")
            if method == "cosine":
                config.update(min_score=COSINE_MIN_SCORE, embedding=model_info)
            else:
                config.update(min_score=0, positive_scores_only=True, k1=1.2, b=0.75)

            def ask_case(case):
                return query(factory, clients[case["actor"]], case["question"], method, provider, vectors)

            run_file = run_cases(dataset, fingerprint, config, ask_case, archive)
            scores = score(archive / "dataset.json", run_file)
            score_file = archive / f"{method}-score.json"
            write_json(score_file, scores)
            manifest["runs"][method] = dict(raw=run_file.name, score=score_file.name, summary=scores["summary"])
    # 离开事务后才发布归档，保留失败题及其耗时，避免和正常拒答混淆。
    repo = DATA.parents[2]
    digest = hashlib.sha256()
    for folder in ("backend/app", "backend/scripts", "packages/deeprag/src", "packages/agenteval/src"):
        for path in sorted((repo / folder).rglob("*.py")):
            digest.update(f"{path.relative_to(repo).as_posix()} {file_digest(path)}\n".encode())
    manifest["source_sha256"] = digest.hexdigest()
    write_json(archive / "comparison.json", manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parent = parser.parse_args(argv).output_dir
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as work:
        archive = Path(work) / "archive"
        archive.mkdir()
        report = compare(archive)
        destination = parent / f"comparison-{uuid4().hex}"
        archive.rename(destination)
    print(destination / "comparison.json")
    return int(any(group["summary"]["failures"] for group in report["runs"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
