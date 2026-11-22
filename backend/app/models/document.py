from sqlalchemy import Table
from sqlalchemy.orm import deferred

from app.db.base import Base
from app.db.knowledge_v4 import columns
from app.models.identity import TABLE_OPTIONS


def table(name):
    return Table(name, Base.metadata, *columns(name), **TABLE_OPTIONS)


class Document(Base):
    __table__ = table("knowledge_documents")


class Version(Base):
    __table__ = table("document_versions")
    original = deferred(__table__.c.original)


class Chunk(Base):
    __table__ = table("document_chunks")


class Vector(Base):
    __table__ = table("document_vectors")
