"""按同一个截止时间串行调度模型及工具。"""

import asyncio
from collections import deque
from dataclasses import dataclass
import json
import math
from time import perf_counter
from typing import Any, Protocol

from pydantic import ValidationError

from .chat import ModelAuthenticationError, ModelProtocolError, ModelReply, ModelTimeoutError, ToolCall
from .registry import ToolRegistry, UnknownToolError


class Model(Protocol):
    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], *, remaining_seconds: float,
    ) -> ModelReply: ...


@dataclass(frozen=True)
class Step:
    kind: str
    state: str
    elapsed_ms: float
    remaining_seconds: float
    tool: str | None = None
    call_id: str | None = None


@dataclass(frozen=True)
class RunResult:
    state: str
    reason: str
    steps: tuple[Step, ...]
    answer: str | None = None


def _assistant_message(calls: tuple[ToolCall, ...]) -> dict:
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": call.id, "type": "function", "function": {
            "name": call.name, "arguments": json.dumps(call.arguments, ensure_ascii=False, allow_nan=False),
        }} for call in calls
    ]}


_cancelled_steps: set[asyncio.Task] = set()


class _DeadlineExpired(TimeoutError):
    pass


def _discard_late_result(task: asyncio.Task) -> None:
    _cancelled_steps.discard(task)
    if not task.cancelled():
        task.exception()


async def _wait_until(operation, deadline: float):
    task = asyncio.create_task(operation)
    try:
        done, _ = await asyncio.wait({task}, timeout=max(0, deadline - perf_counter()))
        if not done or perf_counter() >= deadline:
            raise _DeadlineExpired
        return task.result()
    finally:
        # 取消可能需要额外时间。只回收迟到结果，后台任务没有修改轨迹或继续调度的入口。
        if not task.done():
            task.cancel()
            _cancelled_steps.add(task)
            task.add_done_callback(_discard_late_result)
        elif not task.cancelled():
            task.exception()


async def run_agent(
    question: str, model: Model, registry: ToolRegistry, *, timeout_seconds: float = 90, max_steps: int = 8,
) -> RunResult:
    if not question.strip():
        raise ValueError("问题不能为空")
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("步数上限必须是正整数")
    if not math.isfinite(timeout_seconds) or timeout_seconds < 0:
        raise ValueError("运行时限必须是非负有限秒数")

    # 使用高分辨率单调时钟，便于在 Windows 上观测很快的本地工具步骤。
    deadline = perf_counter() + timeout_seconds
    tools = registry.describe()
    messages = [{"role": "user", "content": question}]
    steps: list[Step] = []
    pending: deque[ToolCall] = deque()

    async def dispatch(call: ToolCall | None):
        remaining = deadline - perf_counter()
        if remaining <= 0:
            raise _DeadlineExpired
        if call is None:
            return await model.complete(messages, tools, remaining_seconds=remaining)
        result = await registry.invoke_async(call.name, call.arguments, remaining_seconds=remaining)
        return await asyncio.to_thread(json.dumps, result, ensure_ascii=False, allow_nan=False)

    while True:
        start = perf_counter()
        if start >= deadline:
            return RunResult("timeout", "deadline", tuple(steps))
        if len(steps) >= max_steps:
            return RunResult("step_limit", "max_steps", tuple(steps))

        call = pending.popleft() if pending else None
        kind = "tool" if call else "model"
        state, reason, answer = "completed", None, None
        try:
            reply = await _wait_until(dispatch(call), deadline)
            if call:
                messages.append({"role": "tool", "tool_call_id": call.id, "content": reply})
            elif isinstance(reply, str):
                reason, answer = "final_answer", reply
            elif isinstance(reply, tuple) and reply:
                # 同轮多个工具共用一条助手消息，每个观察用供应商返回的编号配对。
                messages.append(_assistant_message(reply))
                pending.extend(reply)
            else:
                raise ModelProtocolError("模型响应格式无效")
        except _DeadlineExpired:
            state, reason = "timeout", "deadline"
        except (TimeoutError, ModelTimeoutError):
            state, reason = "timeout", f"{kind}_timeout"
        except UnknownToolError:
            state, reason = "failed", "unknown_tool"
        except ValidationError:
            state, reason = "failed", "invalid_arguments"
        except ModelAuthenticationError:
            state, reason = "failed", "model_authentication"
        except ModelProtocolError:
            state, reason = "failed", "model_protocol"
        except Exception:
            state, reason = "failed", f"{kind}_error"

        end = perf_counter()
        if end >= deadline:
            state, reason, answer = "timeout", "deadline", None
        steps.append(Step(kind, state, round((end - start) * 1000, 3), deadline - start,
                          call.name if call else None, call.id if call else None))
        if reason is not None:
            return RunResult(state, reason, tuple(steps), answer)
