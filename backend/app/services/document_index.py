"""Embedding provider and permission-scoped MySQL index."""
import json
import math
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sqlalchemy import select
from app.models.document import Chunk, Document, Vector, Version
from app.services.documents import visibility


class ProcessingError(ValueError):
    pass


class ModelTimeout(ProcessingError):
    pass


class Embeddings(Protocol):
    model: str
    dimension: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class HttpEmbeddings:
    def __init__(self, settings):
        self.url = settings.embedding_url
        self.model = settings.embedding_model
        self.dimension = settings.embedding_dimension
        self.key = settings.embedding_key

    def embed(self, texts):
        if not (self.url and self.model and self.dimension):
            raise ProcessingError("尚未配置 Embedding 地址、模型或维度")
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key.get_secret_value()
        body = json.dumps({"model": self.model, "input": texts}).encode()
        try:
            req = Request(str(self.url), data=body, headers=headers, method="POST")
            with build_opener(NoRedirect()).open(req, timeout=30) as response:
                payload = response.read(16 * 1024 * 1024 + 1)
            if len(payload) > 16 * 1024 * 1024:
                raise ProcessingError("Embedding 响应超过大小限制")
            result = json.loads(payload)
            if result.get("model", self.model) != self.model:
                raise ProcessingError("Embedding 响应模型不符")
            usage = result.get("usage") or {}
            tokens = usage.get("total_tokens")
            self.last_tokens = tokens if type(tokens) is int and tokens >= 0 else None
            rows = sorted(result["data"], key=lambda x: x["index"])
            if [row["index"] for row in rows] != list(range(len(texts))):
                raise ProcessingError("Embedding 返回的序号不完整")
            return [row["embedding"] for row in rows]
        except HTTPError as error:
            raise ProcessingError(f"Embedding 服务返回 HTTP {error.code}") from None
        except TimeoutError:
            raise ModelTimeout("Embedding 服务超时") from None
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise ModelTimeout("Embedding 服务超时") from None
            raise ProcessingError("Embedding 服务不可用") from None
        except (KeyError, TypeError, AttributeError, ValueError):
            raise ProcessingError("Embedding 服务不可用或响应格式错误") from None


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


def validate_vectors(rows, count, dimension):
    if len(rows) != count or any(not isinstance(v, list) or len(v) != dimension or
            any(type(n) not in (float, int) or not math.isfinite(n) for n in v) for v in rows):
        raise ProcessingError("Embedding 数量、维度或数值无效")
