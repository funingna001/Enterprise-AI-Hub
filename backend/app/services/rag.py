import hashlib
from time import monotonic
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select

from app.core.security import utc_now
from app.models import RagRequest
from app.services import identity, rag_chat, tasks
from app.services.document_index import HttpEmbeddings, ModelTimeout, ProcessingError, validate_vectors
from app.services.rag_retrieval import candidate_query, extract, materialize, ranked_chunks, sources_query

FAILURES = {
    "timeout": (504, "模型服务超时，请重试"),
    "model": (503, "模型服务不可用或响应无效，请检查后端模型配置"),
    "changed": (409, "资料或访问权限已变化，请重新提问"),
    "unfinished": (409, "上次请求未完成，请重新提问"),
}


def replay(session, actor, payload, record, fingerprint):
    if record.fingerprint != fingerprint:
        raise HTTPException(409, "请求编号已用于其他问题")
    if record.state == "running":
        if utc_now() - record.started_at > timedelta(minutes=3):
            raise HTTPException(*FAILURES["unfinished"])
        raise HTTPException(409, "同一提问正在处理，请稍后使用相同请求编号重试")
    if record.state == "failed":
        raise HTTPException(*FAILURES[record.error_code])
    return materialize(session, actor, payload.task_id, record.spans)


def ask(session, actor, token, payload, settings):
    started = monotonic()
    question = " ".join(payload.question.split())
    task_id = payload.task_id
    if task_id is not None:
        tasks.get_task(session, actor, task_id)
    fingerprint = hashlib.sha256(f"{task_id}\0{question}".encode()).hexdigest()
    # resolve_actor holds the organization lock until this short reservation commits.
    record = session.scalar(select(RagRequest).where(RagRequest.actor_id == actor.id,
                                                      RagRequest.request_id == str(payload.request_id)))
    if record is not None:
        return replay(session, actor, payload, record, fingerprint)
    provider = HttpEmbeddings(settings)
    use_chat = bool(settings.rag_chat_model or settings.rag_chat_url)
    record = RagRequest(actor_id=actor.id, request_id=str(payload.request_id), fingerprint=fingerprint,
                        state="running", started_at=utc_now(), embedding_model=provider.model,
                        answer_model=settings.rag_chat_model if use_chat else "extract-v1")
    session.add(record)
    session.flush()
    receipt_id = record.id
    usage = {"question_chars": len(question), "context_chars": 0, "retrieved_chunks": 0}
    session.commit()

    def refresh_actor():
        session.rollback()
        session.expire_all()
        return identity.authenticate(session, token, lock=True)[0]

    def finish(state, spans, error_code=None):
        saved = session.get(RagRequest, receipt_id)
        saved.state, saved.spans, saved.error_code = state, spans, error_code
        saved.usage, saved.elapsed_ms = usage, round((monotonic() - started) * 1000)
        session.commit()

    try:
        actor = refresh_actor()
        if task_id is not None:
            tasks.get_task(session, actor, task_id)
        if not session.execute(candidate_query(actor, task_id, provider).limit(1)).first():
            # Distinguish an empty visible corpus from a missing/incompatible model.
            if session.execute(sources_query(actor, task_id).limit(1)).first():
                raise ProcessingError("索引与问题模型不匹配")
            answer = materialize(session, actor, task_id, [])
            finish("done", [])
            return answer
        session.commit()
        vectors = provider.embed([question])
        validate_vectors(vectors, 1, provider.dimension)
        if getattr(provider, "last_tokens", None) is not None:
            usage["embedding_tokens"] = provider.last_tokens
        actor = refresh_actor()
        if task_id is not None:
            tasks.get_task(session, actor, task_id)
        context = ranked_chunks(session, actor, task_id, provider, vectors[0], settings)
        usage.update(context_chars=sum(map(len, context.values())), retrieved_chunks=len(context))
        session.commit()
        if use_chat and context:
            spans = rag_chat.generate(settings, question, context, usage)
        else:
            spans = extract(question, context)
        actor = refresh_actor()
        answer = materialize(session, actor, task_id, spans)
        finish("done", spans)
        return answer
    except Exception as error:
        session.rollback()
        if isinstance(error, ModelTimeout):
            code = "timeout"
        elif isinstance(error, ProcessingError):
            code = "model"
        else:
            code = "changed" if isinstance(error, HTTPException) else "unfinished"
        finish("failed", [], code)
        if isinstance(error, ProcessingError):
            raise HTTPException(*FAILURES[code]) from None
        raise
