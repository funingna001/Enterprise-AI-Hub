import hashlib
from pathlib import PurePosixPath
from fastapi import HTTPException
from sqlalchemy import and_, or_, select

from app.core.security import utc_now
from app.models.document import Document, Version
from app.services.audit import mutation
from app.services.exceptions import PermissionDeniedError

MAX_BYTES = 2 * 1024 * 1024


def validate_file(name, data):
    if not name or len(name) > 200 or any(ord(c) < 32 or c in "/\\" for c in name):
        raise HTTPException(422, "文件名无效")
    if PurePosixPath(name).suffix.lower() not in {".txt", ".md"}:
        raise HTTPException(415, "仅支持 UTF-8 TXT 和 Markdown 文件")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "文件超过 2 MiB")
    if data.lstrip().startswith(b"%PDF-"):
        raise HTTPException(415, "不支持 PDF 或扫描件")
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(415, "文件必须采用 UTF-8 编码") from None
    if any(ord(c) < 32 and c not in "\r\n\t" for c in content):
        raise HTTPException(415, "文件包含二进制内容")


def visibility(actor):
    scope = or_(Document.owner_id == actor.id, Document.scope == "organization")
    if actor.department_id is not None:
        scope = or_(scope, and_(Document.scope == "department", Document.department_id == actor.department_id))
    org = Document.organization_id == actor.organization_id
    return org if actor.role == "org_admin" else and_(org, scope)


def can_manage(actor, doc):
    return actor.role == "org_admin" or actor.id == doc.owner_id or (
        actor.role == "department_lead" and doc.scope == "department" and doc.department_id == actor.department_id)


def find(session, actor, doc_id, write=False):
    query = select(Document).where(Document.id == doc_id, visibility(actor))
    doc = session.scalar(query.with_for_update() if write else query)
    if doc is None:
        raise HTTPException(404, "文档不存在")
    if write and not can_manage(actor, doc):
        raise PermissionDeniedError("无权管理此文档")
    return doc


def summary(actor, doc):
    return {**{c.name: getattr(doc, c.name) for c in Document.__table__.columns}, "can_manage": can_manage(actor, doc)}


def listing(session, actor, page):
    rows = session.scalars(select(Document).where(visibility(actor)).order_by(Document.id.desc())
                           .offset(page.offset).limit(page.limit))
    return [summary(actor, d) for d in rows]


def detail(session, actor, doc):
    versions = session.scalars(select(Version).where(Version.document_id == doc.id).order_by(Version.number.desc())).all()
    return {**summary(actor, doc), "versions": versions}


def validate_scope(scope, department):
    if scope == "department" and department is None:
        raise HTTPException(422, "部门可见范围需要所属部门")


def upload(session, actor, name, data, scope, doc_id=None):
    validate_file(name, data)
    with mutation(session, actor, "upload", "document", doc_id) as operation:
        if doc_id is None:
            validate_scope(scope, actor.department_id)
            doc = Document(name=name, scope=scope, department_id=actor.department_id, owner_id=actor.id,
                           organization_id=actor.organization_id, latest_number=0)
            session.add(doc)
            session.flush()
            operation.resource_id = doc.id
        else:
            doc = find(session, actor, doc_id, True)
        doc.latest_number += 1
        session.add(Version(document_id=doc.id, number=doc.latest_number, filename=name, original=data,
                            uploader_id=actor.id, size=len(data), checksum=hashlib.sha256(data).hexdigest(),
                            created_at=utc_now(), state="pending", progress=0))
        session.flush()
        return detail(session, actor, doc)


def version(session, doc, number, lock=False):
    query = select(Version).where(Version.document_id == doc.id, Version.number == number)
    row = session.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "版本不存在")
    return row


def change_scope(session, actor, doc_id, scope):
    with mutation(session, actor, "change_scope", "document", doc_id):
        doc = find(session, actor, doc_id, True)
        validate_scope(scope, doc.department_id)
        doc.scope = scope
        return detail(session, actor, doc)


def retry(session, actor, doc_id, number):
    with mutation(session, actor, "retry", "document", doc_id):
        doc = find(session, actor, doc_id, True)
        row = version(session, doc, number, True)
        if row.state != "failed":
            raise HTTPException(409, "仅失败版本可重试")
        row.state, row.error, row.progress = "pending", None, 0
        return detail(session, actor, doc)


def remove(session, actor, doc_id):
    with mutation(session, actor, "delete", "document", doc_id):
        session.delete(find(session, actor, doc_id, True))
