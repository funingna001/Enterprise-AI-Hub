from sqlalchemy import Table
from app.db.base import Base
from app.db.rag_v5 import columns
from app.models.identity import TABLE_OPTIONS


class TaskDocument(Base):
    __table__ = Table("task_documents", Base.metadata, *columns("task_documents"), **TABLE_OPTIONS)


class RagRequest(Base):
    __table__ = Table("rag_requests", Base.metadata, *columns("rag_requests"), **TABLE_OPTIONS)
