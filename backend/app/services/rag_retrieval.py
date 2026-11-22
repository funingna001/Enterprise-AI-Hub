"""Rank only current, visible chunks. Persist references as immutable character ranges."""
from heapq import nlargest
import math
import re
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Chunk, Document, Vector, Version
from app.schemas.rag import Answer, Source
from app.services import documents, task_documents, tasks
from app.services.document_index import MysqlIndex, ProcessingError, validate_vectors


def sources_query(actor, task_id=None):
    statement = (select(Chunk.id.label("chunk_id"), Chunk.ordinal, Chunk.line_start, Chunk.line_end,
                        Chunk.body.label("text"), Chunk.section, Document.name,
                        Version.number.label("version"), Document.id.label("document_id"))
                 .join_from(Chunk, Version, Chunk.version_id == Version.id)
                 .join(Document, Version.document_id == Document.id)
                 .where(documents.visibility(actor), Document.active_number == Version.number, Version.state == "ready"))
    if task_id is not None:
        statement = statement.where(Document.id.in_(task_documents.linked_ids(task_id)))
    return statement


def open_source(session, actor, doc_id, version, ordinal):
    row = session.execute(sources_query(actor).where(Document.id == doc_id, Version.number == version,
                                                     Chunk.ordinal == ordinal)).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "来源已失效或不可访问")
    return Source(**row)


def candidate_query(actor, task_id, provider):
    statement = MysqlIndex().visible_entries(actor).where(Vector.model == provider.model,
                                                         Vector.dimension == provider.dimension)
    if task_id is not None:
        statement = statement.where(Document.id.in_(task_documents.linked_ids(task_id)))
    return statement.with_only_columns(Chunk.id, Chunk.body, Vector.embedding)


def ranked_chunks(session, actor, task_id, provider, query_vector, settings):
    validate_vectors([query_vector], 1, provider.dimension)
    norm = math.hypot(*query_vector)
    if not norm:
        raise ProcessingError("问题向量无效")

    def scored():
        rows = session.execute(candidate_query(actor, task_id, provider).execution_options(yield_per=128))
        for chunk_id, body, vector in rows:
            validate_vectors([vector], 1, provider.dimension)
            length = math.hypot(*vector)
            if length:
                score = sum((a / norm) * (b / length) for a, b in zip(query_vector, vector, strict=True))
                if score >= settings.rag_min_score:
                    yield score, chunk_id, body

    ranked = nlargest(settings.rag_top_k, scored(), key=lambda item: (item[0], -item[1]))
    remaining = settings.rag_context_chars
    context = {}
    for _, chunk_id, body in ranked:
        if len(body) <= remaining:
            context[chunk_id] = body
            remaining -= len(body)
        elif not context:
            # Do not turn a truncated condition or sentence into evidence.
            end = max((m.end() for m in re.finditer(r"[。！？.!?\n]", body[:remaining])), default=0)
            if end:
                context[chunk_id] = body[:end]
                remaining -= end
    return context


def terms(text):
    text = text.casefold()
    words = set(re.findall(r"[a-z]+|[0-9]+", text))
    for part in re.findall(r"[\u3400-\u9fff]+", text):
        words.update(part[i:i+2] for i in range(len(part)-1))
    return words - {"什么", "多少", "如何", "哪些", "需要", "可以", "请问", "怎么", "是否", "的是", "the", "what", "is"}


def extract(question, context):
    keys = terms(question)
    best = []
    for chunk_id, body in context.items():
        for match in re.finditer(r"[^。！？!?\n]+[。！？!?]?", body):
            sentence = match.group().strip()
            if not sentence or sentence.startswith("#"):
                continue
            overlap = len(keys & terms(sentence))
            # A shared topic word alone is weak evidence for a different fact.
            if overlap and overlap / len(keys) >= 0.45:
                offset = body.index(sentence, match.start())
                best.append((overlap, [chunk_id, offset, offset + len(sentence)]))
    if not best:
        return []
    # One self-contained passage keeps the default answer concise.
    return [max(best, key=lambda item: item[0])[1]]


def materialize(session, actor, task_id, spans):
    if task_id is not None:
        tasks.get_task(session, actor, task_id)
    if not spans:
        return Answer(status="insufficient", answer="当前可访问的资料中没有足够依据回答这个问题。", citations=[])
    ids = [item[0] for item in spans]
    rows = session.execute(sources_query(actor, task_id).where(Chunk.id.in_(ids))).mappings()
    lookup = {r["chunk_id"]: Source(**r) for r in rows}
    if set(ids) != lookup.keys():
        raise HTTPException(409, "资料范围或版本已变化，请重新提问")
    citations = []
    lines = []
    for chunk_id, start, end in spans:
        source = lookup[chunk_id]
        quote = source.text[start:end]
        citations.append(source.model_copy(update={"text": quote}))
        lines.append(f"{quote} [{len(citations)}]")
    return Answer(status="answered", answer="\n".join(lines), citations=citations)
