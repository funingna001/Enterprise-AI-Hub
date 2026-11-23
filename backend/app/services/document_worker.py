import logging
import re
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import and_, or_, select, update
from app.core.security import utc_now
from app.models.document import Document, Version
from app.services.document_index import Embeddings, IndexStore, ProcessingError, validate_vectors

LEASE = timedelta(minutes=3)


def split_document(raw, filename, max_chars=1000):
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    pieces = []
    headings = []
    lines = []
    length = 0
    start = end = 1

    def flush():
        if lines:
            pieces.append(dict(body="\n".join(lines), line_start=start, line_end=end, section=" / ".join(headings)))
            lines.clear()
            if len(pieces) > 8192:
                raise ProcessingError("片段超过 8192 个，请拆分文档")

    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        line = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.+)$", line) if filename.lower().endswith(".md") else None
        if heading or not line:
            flush()
            length = 0
            if heading:
                depth = len(heading[1])
                headings[depth-1:] = []
                headings.extend([""] * (depth - 1 - len(headings)))
                headings.append(heading[2][:200])
        for offset in range(0, len(line), max_chars):
            part = line[offset:offset+max_chars]
            if length + len(part) + 1 > max_chars:
                flush()
                length = 0
            if not lines:
                start = number
            end = number
            lines.append(part)
            length += len(part) + 1
    flush()
    if not pieces:
        raise ProcessingError("文档没有可切分的文本")
    return pieces


def process_one(factory, provider: Embeddings, index: IndexStore, *, document_id=None, chunk_chars=1000):
    token = uuid4().hex
    now = utc_now()
    with factory.begin() as session:
        query = select(Version).where(or_(Version.state == "pending",
            and_(Version.state == "processing", Version.expires < now)))
        if document_id is not None:
            query = query.where(Version.document_id == document_id)
        row = session.scalar(query.order_by(Version.id).limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False
        row.state, row.lease, row.expires, row.progress = "processing", token, now + LEASE, 1
        vid, did, raw, filename = row.id, row.document_id, row.original, row.filename

    owned = (Version.id == vid, Version.lease == token)
    try:
        pieces = split_document(raw, filename, chunk_chars)
        vectors = []
        for start in range(0, len(pieces), 16):
            with factory.begin() as session:
                count = session.execute(update(Version).where(*owned).values(
                    expires=utc_now()+LEASE, progress=5+90*start//len(pieces))).rowcount
                if not count:
                    return True
            batch = pieces[start:start+16]
            values = provider.embed([p["body"] for p in batch])
            validate_vectors(values, len(batch), provider.dimension)
            vectors.extend(values)
        with factory.begin() as session:
            doc = session.scalar(select(Document).where(Document.id == did).with_for_update())
            row = session.scalar(select(Version).where(*owned).with_for_update())
            if doc is not None and row is not None:
                index.publish(session, row, pieces, vectors, provider)
                if row.number > (doc.active_number or 0):
                    doc.active_number = row.number
                row.state, row.progress, row.error = "ready", 100, None
                row.lease = row.expires = None
    except Exception as error:
        message = str(error) if isinstance(error, ProcessingError) else "处理失败，请核对服务配置后重试"
        logging.getLogger(__name__).warning("文档版本 %d 处理失败 (%s)", vid, type(error).__name__)
        with factory.begin() as session:
            session.execute(update(Version).where(*owned).values(state="failed", error=message, lease=None, expires=None))
    return True
