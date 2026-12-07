import asyncio
import json
import unittest
from unittest.mock import Mock

import httpx
from pydantic import SecretStr

from agentcore import (
    ChatCompletionsAdapter, ModelAuthenticationError, ModelError, ModelProtocolError,
    ModelTimeoutError, ToolCall, create_example_registry,
)


def choice(reason, **message):
    return {"choices": [{"finish_reason": reason, "message": {"role": "assistant", **message}}]}


def tool_call(call_id="call-1", name="text_length", arguments='{"text":"任务十"}'):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


class ChatTests(unittest.IsolatedAsyncioTestCase):
    async def make_adapter(self, handler, timeout=5, url="https://example.invalid/v1/chat/completions"):
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.addAsyncCleanup(client.aclose)
        return ChatCompletionsAdapter(
            client, url=url, model="fixture",
            api_key=SecretStr("test-only-value"), timeout_seconds=timeout,
        )

    async def test_tool_selection_preserves_ids_names_arguments_and_order(self):
        registry = create_example_registry()
        messages = [{"role": "user", "content": "计算两段文本的长度"}]

        def respond(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer test-only-value")
            self.assertEqual(json.loads(request.content), {
                "model": "fixture", "messages": messages, "stream": False,
                "tools": [{"type": "function", "function": registry.describe()[0]}],
            })
            return httpx.Response(200, json=choice("tool_calls", tool_calls=[
                tool_call(), tool_call("call-2", arguments='{"text":"a"}'),
            ]))

        adapter = await self.make_adapter(respond)
        calls = await adapter.complete(messages, registry.describe(), remaining_seconds=2)
        self.assertEqual(calls, (
            ToolCall("call-1", "text_length", {"text": "任务十"}),
            ToolCall("call-2", "text_length", {"text": "a"}),
        ))

    async def test_final_message(self):
        adapter = await self.make_adapter(lambda _: httpx.Response(200, json=choice("stop", content="完成。")))
        self.assertEqual(await adapter.complete([], [], remaining_seconds=2), "完成。")

    async def test_disable_thinking_only_for_deepseek_tool_requests(self):
        registry = create_example_registry()
        for host, tools, expected in (
            ("api.deepseek.com", registry.describe(), {"type": "disabled"}),
            ("api.deepseek.com", [], None),
            ("api.deepseek.com.example.invalid", registry.describe(), None),
        ):
            with self.subTest(host=host, tools=bool(tools)):
                def respond(request):
                    body = json.loads(request.content)
                    if expected is None:
                        self.assertNotIn("thinking", body)
                    else:
                        self.assertEqual(body["thinking"], expected)
                    return httpx.Response(200, json=choice("stop", content="完成。"))

                adapter = await self.make_adapter(respond, url=f"https://{host}/chat/completions")
                await adapter.complete([], tools, remaining_seconds=2)

    async def test_rejects_malformed_and_incomplete_replies(self):
        invalid = [
            {}, choice("length", content="截断"), choice("stop", content=None),
            choice("stop", content="完成", tool_calls=[tool_call()]), choice("tool_calls", tool_calls=[]),
            choice("tool_calls", tool_calls=[tool_call(), tool_call()]),
            choice("tool_calls", tool_calls=[tool_call(call_id=" ")]),
            choice("tool_calls", tool_calls=[tool_call(name="")]),
            choice("tool_calls", tool_calls=[tool_call(arguments="private-broken-json")]),
            choice("tool_calls", tool_calls=[tool_call(arguments="[]")]),
            choice("tool_calls", tool_calls=[tool_call(arguments={"text": "wrong encoding"})]),
        ]
        for response in [*(httpx.Response(200, json=item) for item in invalid),
                         httpx.Response(200, content=b"private-invalid-response")]:
            with self.subTest(response=response):
                adapter = await self.make_adapter(lambda _: response)
                with self.assertRaises(ModelProtocolError) as caught:
                    await adapter.complete([], [], remaining_seconds=2)
                self.assertEqual(str(caught.exception), "模型响应格式无效")

    async def test_errors_only_expose_safe_categories(self):
        for status, category in [(401, ModelAuthenticationError), (403, ModelAuthenticationError),
                                 (504, ModelTimeoutError), (503, ModelError)]:
            with self.subTest(status=status):
                adapter = await self.make_adapter(lambda _: httpx.Response(status, text="private-upstream-body"))
                with self.assertRaises(category) as caught:
                    await adapter.complete([], [], remaining_seconds=2)
                self.assertIs(type(caught.exception), category)
                self.assertNotIn("private", str(caught.exception))
                self.assertNotIn("test-only-value", str(caught.exception))

    async def test_transport_errors_are_sanitized(self):
        for error, category in [(httpx.ConnectError("secret-host"), ModelError),
                                (httpx.ReadTimeout("secret-host"), ModelTimeoutError)]:
            adapter = await self.make_adapter(Mock(side_effect=error))
            with self.assertRaises(category) as caught:
                await adapter.complete([], [], remaining_seconds=2)
            self.assertNotIn("secret-host", str(caught.exception))

    async def test_exhausted_budget_sends_no_request(self):
        handler = Mock()
        adapter = await self.make_adapter(handler)
        for remaining in [0, -1]:
            with self.assertRaises(ModelTimeoutError):
                await adapter.complete([], [], remaining_seconds=remaining)
        handler.assert_not_called()


class DeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def check_slow_response(self, remaining, timeout):
        chunks = 0
        disconnected = asyncio.Event()

        async def drip(reader, writer):
            nonlocal chunks
            try:
                headers = await reader.readuntil(b"\r\n\r\n")
                length = next(line.split(b":")[1] for line in headers.lower().splitlines()
                              if line.startswith(b"content-length:"))
                await reader.readexactly(int(length))
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 40\r\n\r\n")
                # 每 30 ms 发送一个字节；若只有单次读取超时，约 1.2 秒后才会读完。
                for _ in range(40):
                    writer.write(b" ")
                    await writer.drain()
                    chunks += 1
                    try:
                        if not await asyncio.wait_for(reader.read(1), timeout=0.03):
                            break
                    except TimeoutError:
                        continue
            except ConnectionError:
                pass
            finally:
                writer.close()
                disconnected.set()

        async with await asyncio.start_server(drip, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            async with httpx.AsyncClient(trust_env=False) as client:
                adapter = ChatCompletionsAdapter(client, url=f"http://127.0.0.1:{port}/v1/chat/completions",
                                                 model="slow-fixture", timeout_seconds=timeout)
                loop = asyncio.get_running_loop()
                start = loop.time()
                with self.assertRaises(ModelTimeoutError):
                    await adapter.complete([], [], remaining_seconds=remaining)
                elapsed = loop.time() - start
                await asyncio.wait_for(disconnected.wait(), timeout=0.5)
        limit = min(remaining, timeout)
        self.assertGreaterEqual(chunks, 2)
        self.assertGreaterEqual(elapsed, limit - 0.03)
        self.assertLess(elapsed, limit + 0.15)

    async def test_remaining_budget_bounds_entire_body(self):
        await self.check_slow_response(remaining=0.25, timeout=2)

    async def test_shorter_configured_timeout_bounds_entire_body(self):
        await self.check_slow_response(remaining=2, timeout=0.25)
