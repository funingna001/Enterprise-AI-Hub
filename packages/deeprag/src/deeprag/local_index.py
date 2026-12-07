"""小语料 JSON 索引，只保存检索所需的数据。"""
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from .chunking import split_document
from .embeddings import ProcessingError, validate_vectors
from .retrieval import extract, rank, rank_bm25


RETRIEVAL_METHODS = ("cosine", "bm25")


def _validate_retrieval(retrieval, provider):
    if retrieval not in RETRIEVAL_METHODS:
        raise ValueError("检索策略须为 cosine 或 bm25")
    if retrieval == "cosine" and provider is None:
        raise ValueError("余弦检索需要配置向量服务")


def build_index(directory, target, provider=None, *, retrieval="cosine"):
    _validate_retrieval(retrieval, provider)
    if not directory.is_dir():
        raise ValueError("语料目录不存在")
    if target.suffix.lower() != ".json":
        raise ValueError("索引文件须使用 .json 后缀")
    chunks = []
    for path in sorted(directory.rglob("*")):
        if path.suffix.lower() not in {".txt", ".md"} or path.is_symlink() or not path.is_file():
            continue
        source = path.relative_to(directory).as_posix()
        try:
            pieces = split_document(path.read_bytes(), path.name)
        except ValueError as error:
            raise ValueError(f"{source} 切分失败：{error}") from error
        chunks.extend(dict(piece, path=source) for piece in pieces)
    if not chunks:
        raise ValueError("目录中没有可索引的 TXT/MD 文本")

    if retrieval == "cosine":
        for offset in range(0, len(chunks), 16):
            batch = chunks[offset:offset + 16]
            vectors = provider.embed([chunk["body"] for chunk in batch])
            validate_vectors(vectors, len(batch), provider.dimension)
            for chunk, vector in zip(batch, vectors, strict=True):
                chunk["vector"] = vector
        payload = dict(version=1, model=provider.model, dimension=provider.dimension, chunks=chunks)
    else:
        # 新版本标识纯文本索引，旧版读取器也能明确报告不兼容。
        payload = dict(version=2, chunks=chunks)
    # 准备完整后在同一目录原子替换，重建失败时旧索引仍可查询。
    with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        staging.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        staging.replace(target)
    finally:
        staging.unlink(missing_ok=True)
    return len(chunks)


def query_index(target, question, provider=None, top_k=5, min_score=None, *, retrieval="cosine"):
    result = query_index_with_trace(target, question, provider, top_k, min_score, retrieval=retrieval)
    return {key: result[key] for key in ("status", "answer", "citations")}


def query_index_with_trace(target, question, provider=None, top_k=5, min_score=None, *, retrieval="cosine"):
    """返回本次查询的答案、引用以及按实际排序保留的候选片段。"""
    _validate_retrieval(retrieval, provider)
    if not question.strip() or type(top_k) is not int or top_k < 1:
        raise ValueError("需要非空问题及正整数 top-k")
    if min_score is None:
        min_score = 0.55 if retrieval == "cosine" else 0.0
    if not math.isfinite(min_score) or min_score < 0 or (retrieval == "cosine" and min_score > 1):
        raise ValueError("min-score 须为非负有限数，余弦阈值上限为 1")
    payload = json.loads(target.read_text(encoding="utf-8"))
    if (not isinstance(payload, dict) or type(payload.get("version")) is not int
            or payload["version"] not in (1, 2)):
        raise ValueError("索引格式或版本无效")
    if retrieval == "cosine":
        if payload["version"] == 2:
            raise ProcessingError("纯文本索引缺少向量，请使用 bm25 查询或使用 cosine 重新建索引")
        if (payload.get("model"), payload.get("dimension")) != (provider.model, provider.dimension):
            raise ProcessingError("查询模型或维度与索引不符，请核对配置或重建索引")
    chunks = payload.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        raise ValueError("索引缺少片段")
    for chunk in chunks:
        if (not isinstance(chunk, dict)
                or not all(isinstance(chunk.get(key), str) for key in ("body", "path", "section"))
                or type(chunk.get("line_start")) is not int or type(chunk.get("line_end")) is not int
                or not 1 <= chunk["line_start"] <= chunk["line_end"]
                or (payload["version"] == 1 and "vector" not in chunk)):
            raise ValueError("索引片段或来源坐标无效")
    if retrieval == "bm25":
        ranked = rank_bm25(((i, chunk["body"]) for i, chunk in enumerate(chunks)), question, top_k, min_score)
    else:
        vectors = provider.embed([question])
        validate_vectors(vectors, 1, provider.dimension)
        rows = ((i, chunk["body"], chunk["vector"]) for i, chunk in enumerate(chunks))
        ranked = rank(rows, vectors[0], provider.dimension, top_k, min_score)
    # 使用摘录器收到的同一批片段，拒答时也能区分没有候选和有候选但依据不足。
    candidates = []
    for position, (score, i, body) in enumerate(ranked, 1):
        chunk = chunks[i]
        candidates.append(dict(rank=position, score=score, path=chunk["path"], section=chunk["section"],
                               line_start=chunk["line_start"], line_end=chunk["line_end"], text=body))
    spans = extract(question, {i: body for _, i, body in ranked})
    if not spans:
        return dict(status="insufficient", answer="资料中没有足够依据回答这个问题。", citations=[], candidates=candidates)
    i, start, end = spans[0]
    chunk = chunks[i]
    body = chunk["body"]
    quote = body[start:end]
    # 按摘录前的换行数还原证据行；长原文行被切开时仍使用片段自身的起始行。
    first = chunk["line_start"] + body.count("\n", 0, start)
    citation = dict(path=chunk["path"], section=chunk["section"], line_start=first,
                    line_end=first + quote.count("\n"), text=quote)
    return dict(status="answered", answer=quote, citations=[citation], candidates=candidates)
