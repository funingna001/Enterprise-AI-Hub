from sqlalchemy import select
from app.models import Document, TaskDocument
from app.services import documents, tasks
from app.services.audit import mutation
from app.services.authorization import require


def linked_ids(task_id):
    return select(TaskDocument.document_id).where(TaskDocument.task_id == task_id)


def listing(session, actor, task_id, page):
    tasks.get_task(session, actor, task_id)
    query = select(Document).where(documents.visibility(actor), Document.id.in_(linked_ids(task_id)))
    rows = session.scalars(query.order_by(Document.id.desc()).offset(page.offset).limit(page.limit))
    return [documents.summary(actor, row) for row in rows]


def change(session, actor, task_id, document_id, attach):
    action = "link_document" if attach else "unlink_document"
    with mutation(session, actor, action, "task", task_id):
        require(actor, "tasks:edit")
        task = tasks._find(session, actor, task_id, lock=True)
        tasks._require_active(task)
        documents.find(session, actor, document_id)
        link = session.scalar(select(TaskDocument).where(TaskDocument.task_id == task_id,
                                                        TaskDocument.document_id == document_id))
        if attach and link is None:
            session.add(TaskDocument(task_id=task_id, document_id=document_id))
        elif not attach and link is not None:
            session.delete(link)
