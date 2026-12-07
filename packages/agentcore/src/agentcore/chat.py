"""单次 Chat Completions 工具选择。调用方管理 HTTP 客户端及整次运行的剩余预算。"""

import asyncio
from dataclasses import dataclass
import json
import math
from typing import Any

import httpx
from pydantic import SecretStr


class ModelError(Exception):
    """可供调用方记录的脱敏错误。"""


class ModelAuthenticationError(ModelError):
    pass


class ModelTimeoutError(ModelError):
    pass


class ModelProtocolError(ModelError):
    pass


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


type ModelReply = str | tuple[ToolCall, ...]


def _invalid_reply() -> ModelProtocolError:
    return ModelProtocolError("模型响应格式无效")


def _reject_constant(value: str) -> None:
    raise ValueError("无效 JSON 数值")


def _decode(data: bytes | bytearray | str) -> Any:
    try:
        return json.loads(data, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise _invalid_reply() from None


def _parse_reply(payload: Any) -> ModelReply:
    match payload:
        case {"choices": [{"finish_reason": reason, "message": {"role": "assistant"} as message}]}:
            pass
        case _:
            raise _invalid_reply()

    calls = message.get("tool_calls")
    if message.get("function_call") is not None:
        raise _invalid_reply()
    if reason == "stop" and (calls is None or calls == []):
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content
    if reason != "tool_calls" or not isinstance(calls, list) or not calls:
        raise _invalid_reply()

    parsed = []
    ids = set()
    for call in calls:
        match call:
            case {"type": "function", "id": str(call_id),
                  "function": {"name": str(name), "arguments": str(raw)}}:
                arguments = _decode(raw)
            case _:
                raise _invalid_reply()
        # 结果将按调用编号回传；重复编号会让两个结果无法配对。
        if not call_id.strip() or call_id in ids or not name.strip() or not isinstance(arguments, dict):
            raise _invalid_reply()
        ids.add(call_id)
        parsed.append(ToolCall(call_id, name, arguments))
    return tuple(parsed)


class ChatCompletionsAdapter:
    def __init__(
        self, client: httpx.AsyncClient, *, url: str, model: str,
        api_key: SecretStr | None = None, timeout_seconds: float = 30,
    ) -> None:
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("单次模型超时必须是有限正数")
        self._client = client
        self._url = url
        self._model = model
        self._key = api_key
        self._timeout = timeout_seconds
        self.last_usage: dict[str, int] | None = None

    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], *, remaining_seconds: float,
    ) -> ModelReply:
        # 每轮独立计量。响应未报告用量时保留未知，不能沿用上一轮。
        self.last_usage = None
        if not math.isfinite(remaining_seconds):
            raise ValueError("剩余预算必须是有限秒数")
        if remaining_seconds <= 0:
            raise ModelTimeoutError("模型调用预算已耗尽")
        limit = min(remaining_seconds, self._timeout)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + limit
        body = {"model": self._model, "messages": messages, "stream": False}
        headers = {"Authorization": f"Bearer {self._key.get_secret_value()}"} if self._key else {}
        try:
            if tools:
                body["tools"] = [{"type": "function", "function": tool} for tool in tools]
                if httpx.URL(self._url).host == "api.deepseek.com":
                    # 工具结果要在下一轮回传；两轮都用非思考模式即可沿用标准工具消息。
                    body["thinking"] = {"type": "disabled"}
            # HTTP 单次读写超时可被持续到达的小块数据反复刷新，外层截止时间覆盖整个请求。
            async with asyncio.timeout_at(deadline):
                async with self._client.stream(
                    "POST", self._url, json=body, headers=headers, timeout=limit, follow_redirects=False,
                ) as response:
                    if response.status_code in (401, 403):
                        raise ModelAuthenticationError("模型服务认证失败")
                    if response.status_code in (408, 504):
                        raise ModelTimeoutError("模型服务超时")
                    if not response.is_success:
                        raise ModelError(f"模型服务返回 HTTP {response.status_code}")
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > 1024 * 1024:
                            raise _invalid_reply()
                        data.extend(chunk)
                payload = _decode(data)
                usage = payload.get("usage") if isinstance(payload, dict) else None
                if isinstance(usage, dict):
                    self.last_usage = {key: usage[key] for key in (
                        "prompt_tokens", "completion_tokens", "total_tokens"
                    ) if type(usage.get(key)) is int and usage[key] >= 0} or None
                reply = _parse_reply(payload)
                # 若最后一块数据或同步解析跨过截止时间，迟到的结果也不能交给调用方。
                if loop.time() >= deadline:
                    raise ModelTimeoutError("模型调用超时")
                return reply
        except (TimeoutError, httpx.TimeoutException):
            raise ModelTimeoutError("模型调用超时") from None
        except httpx.DecodingError:
            raise _invalid_reply() from None
        except (httpx.RequestError, httpx.InvalidURL):
            raise ModelError("模型服务请求失败") from None
