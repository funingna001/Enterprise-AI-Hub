import asyncio
import json
import threading
import unittest
from unittest.mock import AsyncMock, Mock

from agentcore import (
    AsyncTool, ModelAuthenticationError, ModelTimeoutError, Tool, ToolArguments, ToolCall,
    ToolRegistry, create_example_registry, run_agent,
)


class Arguments(ToolArguments):
    text: str


def selection(name="text_length", text="任务十二", call_id="call-1"):
    return ToolCall(call_id, name, {"text": text})


def scripted(*replies):
    model = Mock()
    model.complete = AsyncMock(side_effect=replies)
    return model


class RunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_order_and_pairing_for_two_calls(self):
        calls = (selection(), selection(text="a", call_id="call-2"))
        model = scripted(calls, "长度分别为 4 和 1")
        result = await run_agent("统计长度", model, create_example_registry(), max_steps=4)
        self.assertEqual((result.state, result.answer), ("completed", "长度分别为 4 和 1"))
        self.assertEqual([(s.kind, s.call_id) for s in result.steps],
                         [("model", None), ("tool", "call-1"), ("tool", "call-2"), ("model", None)])
        messages, _ = model.complete.await_args.args
        self.assertEqual([m["role"] for m in messages], ["user", "assistant", "tool", "tool"])
        self.assertEqual([c["id"] for c in messages[1]["tool_calls"]], ["call-1", "call-2"])
        self.assertEqual([(m["tool_call_id"], json.loads(m["content"])) for m in messages[2:]],
                         [("call-1", {"length": 4}), ("call-2", {"length": 1})])

    async def test_direct_answer_fits_one_step(self):
        result = await run_agent("直接回答", scripted("完成"), ToolRegistry(), max_steps=1)
        self.assertEqual((result.reason, result.answer, len(result.steps)), ("final_answer", "完成", 1))

    async def test_step_limit_between_two_tools(self):
        handler = Mock(return_value=1)
        registry = ToolRegistry()
        registry.register(Tool("probe", "测试", Arguments, handler))
        model = scripted((selection("probe"), selection("probe", call_id="call-2")))
        result = await run_agent("预算", model, registry, max_steps=2)
        self.assertEqual((result.state, result.reason, len(result.steps)), ("step_limit", "max_steps", 2))
        handler.assert_called_once()
        model.complete.assert_awaited_once()

    async def test_rejected_calls_do_not_execute(self):
        handler = Mock()
        registry = ToolRegistry()
        registry.register(Tool("probe", "测试", Arguments, handler))
        for call, reason in [(selection("missing"), "unknown_tool"),
                             (selection("probe", text=5), "invalid_arguments")]:
            with self.subTest(reason=reason):
                model = scripted((call,))
                result = await run_agent("测试", model, registry)
                self.assertEqual((result.state, result.reason), ("failed", reason))
                self.assertEqual(result.steps[-1].state, "failed")
                model.complete.assert_awaited_once()
        handler.assert_not_called()

    async def test_tool_exception_and_non_json_observation(self):
        for handler in [Mock(side_effect=KeyError("private")), Mock(return_value=float("nan"))]:
            registry = ToolRegistry()
            registry.register(Tool("probe", "测试", Arguments, handler))
            result = await run_agent("测试", scripted((selection("probe"),)), registry)
            self.assertEqual((result.state, result.reason), ("failed", "tool_error"))
            self.assertNotIn("private", repr(result))

    async def test_model_errors_and_expired_budget(self):
        for error, state, reason in [(ModelTimeoutError(), "timeout", "model_timeout"),
                                     (ModelAuthenticationError(), "failed", "model_authentication")]:
            result = await run_agent("测试", scripted(error), ToolRegistry())
            self.assertEqual((result.state, result.reason), (state, reason))
        model = scripted("迟到")
        result = await run_agent("已超时", model, ToolRegistry(), timeout_seconds=0)
        self.assertEqual((result.state, result.steps), ("timeout", ()))
        model.complete.assert_not_awaited()

    async def test_remaining_budget_decreases_and_late_model_cannot_schedule(self):
        budgets = []
        release = asyncio.Event()
        returned_late = asyncio.Event()

        async def model_reply(messages, tools, *, remaining_seconds):
            budgets.append(("model", remaining_seconds))
            if len(messages) == 1:
                await asyncio.sleep(0.05)
            else:
                try:
                    await release.wait()
                except asyncio.CancelledError:
                    # 模拟上游忽略取消，并在运行结束后仍返回新的工具选择。
                    await release.wait()
                returned_late.set()
            return (selection("probe"),)

        async def tool(args, *, remaining_seconds):
            budgets.append(("tool", remaining_seconds))
            await asyncio.sleep(0.04)
            return 4

        registry = ToolRegistry()
        registry.register(AsyncTool("probe", "记录预算", Arguments, tool))
        model = Mock()
        model.complete = model_reply
        loop = asyncio.get_running_loop()
        start = loop.time()
        try:
            result = await asyncio.wait_for(run_agent("测试", model, registry, timeout_seconds=0.35), 1)
            elapsed = loop.time() - start
            self.assertLess(elapsed, 0.65)
            self.assertGreaterEqual(elapsed, 0.32)
            self.assertFalse(returned_late.is_set())
            self.assertEqual((result.state, result.reason), ("timeout", "deadline"))
            snapshot = result.steps
            self.assertEqual([s.state for s in snapshot], ["completed", "completed", "timeout"])
        finally:
            release.set()
        await asyncio.wait_for(returned_late.wait(), 0.5)
        self.assertEqual((result.state, result.steps, result.answer), ("timeout", snapshot, None))
        self.assertEqual([who for who, _ in budgets], ["model", "tool", "model"])
        first, second, third = [budget for _, budget in budgets]
        self.assertGreater(first, second + 0.03)
        self.assertGreater(second, third + 0.02)
        self.assertGreater(third, 0)

    async def test_blocking_tool_cannot_hold_runner_open(self):
        release = threading.Event()
        finished = threading.Event()

        def blocking(args):
            release.wait(2)
            finished.set()
            return "late"

        registry = ToolRegistry()
        registry.register(Tool("blocking", "阻塞测试", Arguments, blocking))
        model = scripted((selection("blocking"),), "不得调度")
        try:
            result = await asyncio.wait_for(run_agent("测试", model, registry, timeout_seconds=0.2), 0.8)
            self.assertEqual((result.state, result.steps[-1].kind), ("timeout", "tool"))
            self.assertFalse(finished.is_set())
        finally:
            release.set()
        self.assertTrue(await asyncio.to_thread(finished.wait, 0.5))
        model.complete.assert_awaited_once()
        self.assertIsNone(result.answer)
