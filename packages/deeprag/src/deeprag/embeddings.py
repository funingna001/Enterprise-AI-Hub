"""兼容 Embedding HTTP 接口及向量校验。"""
import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ProcessingError(ValueError):
    pass


class ModelTimeout(ProcessingError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class HttpEmbeddings:
    @classmethod
    def from_env(cls):
        url = os.getenv("EMBEDDING_URL", "")
        model = os.getenv("EMBEDDING_MODEL", "").strip()
        dimension = int(os.getenv("EMBEDDING_DIMENSION") or 0)
        endpoint = urlsplit(url)
        if endpoint.scheme not in {"http", "https"} or not endpoint.hostname or not model or dimension < 1:
            raise ValueError("请配置 EMBEDDING_URL、EMBEDDING_MODEL 和正整数 EMBEDDING_DIMENSION")
        return cls(url, model, dimension, os.getenv("EMBEDDING_KEY"))

    def __init__(self, url, model, dimension, key=None):
        self.url = url
        self.model = model
        self.dimension = dimension
        self.key = key

    def embed(self, texts):
        if not (self.url and self.model and self.dimension):
            raise ProcessingError("尚未配置 Embedding 地址、模型或维度")
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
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
        except ProcessingError:
            raise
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


def validate_vectors(rows, count, dimension):
    if len(rows) != count or any(not isinstance(v, list) or len(v) != dimension or
            any(type(n) not in (float, int) or not math.isfinite(n) for n in v) for v in rows):
        raise ProcessingError("Embedding 数量、维度或数值无效")
