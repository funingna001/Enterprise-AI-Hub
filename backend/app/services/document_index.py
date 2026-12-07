"""Embedding provider and permission-scoped MySQL index."""
from typing import Protocol

from deeprag.embeddings import HttpEmbeddings as EmbeddingClient
from deeprag.embeddings import ModelTimeout, NoRedirect, ProcessingError, validate_vectors
from sqlalchemy import select
from app.models.document import Chunk, Document, Vector, Version
from app.services.documents import visibility


class Embeddings(Protocol):
    model: str
    dimension: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HttpEmbeddings(EmbeddingClient):
    def __init__(self, settings):
        key = settings.embedding_key
        super().__init__(settings.embedding_url, settings.embedding_model, settings.embedding_dimension,
                         key.get_secret_value() if key else None)


class IndexStore(Protocol):
    def publish(self, session, version, pieces, vectors, provider): ...
    def visible_entries(self, actor): ...


class MysqlIndex:
    def publish(self, session, version, pieces, vectors, provider):
        chunks = [Chunk(version_id=version.id, ordinal=i, **piece) for i, piece in enumerate(pieces, 1)]
        session.add_all(chunks)
        session.flush()
        session.add_all(Vector(chunk_id=c.id, model=provider.model, dimension=provider.dimension, embedding=v)
                        for c, v in zip(chunks, vectors, strict=True))

    def visible_entries(self, actor):
        return (select(Vector, Chunk, Version.id.label("version_id"), Document.id.label("document_id"),
                       Document.organization_id, Document.scope, Document.department_id, Document.owner_id,
                       Version.number.label("version"), Document.name)
                .join_from(Vector, Chunk, Chunk.id == Vector.chunk_id)
                .join(Version, Version.id == Chunk.version_id).join(Document, Document.id == Version.document_id)
                .where(visibility(actor), Document.active_number == Version.number, Version.state == "ready"))
