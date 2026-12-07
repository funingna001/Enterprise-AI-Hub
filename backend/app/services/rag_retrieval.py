"""Rank only current, visible chunks. Persist references as immutable character ranges."""
from deeprag.retrieval import excerpt_context, extract, rank, terms
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Chunk, Document, Vector, Version
from app.schemas.rag import Answer, Source
from app.services import documents, task_documents, tasks
from app.services.document_index import MysqlIndex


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
    # 先按权限、关联任务和生效版本限制候选，再交给共享排序函数。
    rows = session.execute(candidate_query(actor, task_id, provider).execution_options(yield_per=128))
    ranked = rank(rows, query_vector, provider.dimension, settings.rag_top_k, settings.rag_min_score)
    return excerpt_context(ranked, settings.rag_context_chars)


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
