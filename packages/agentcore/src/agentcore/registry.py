import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict


class ToolArguments(BaseModel):
    """工具参数默认严格区分类型，并拒绝未声明的字段。"""

    model_config = ConfigDict(strict=True, extra="forbid")


@dataclass(frozen=True)
class _Definition[Args: ToolArguments]:
    name: str
    description: str
    parameters: type[Args]


@dataclass(frozen=True)
class Tool[Args: ToolArguments](_Definition[Args]):
    execute: Callable[[Args], Any]


class _AsyncHandler[Args: ToolArguments](Protocol):
    def __call__(self, args: Args, /, *, remaining_seconds: float) -> Awaitable[Any]: ...


@dataclass(frozen=True)
class AsyncTool[Args: ToolArguments](_Definition[Args]):
    execute: _AsyncHandler[Args]


class UnknownToolError(LookupError):
    pass


class ToolExecutionError(Exception):
    pass


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool | AsyncTool] = {}

    def register(self, tool: Tool | AsyncTool) -> None:
        if not isinstance(tool.name, str) or not tool.name.strip() or tool.name != tool.name.strip():
            raise ValueError("工具名不能为空或带有首尾空白")
        if tool.name in self._tools:
            raise ValueError(f"工具已注册: {tool.name}")
        if not isinstance(tool.description, str) or not tool.description.strip():
            raise ValueError("工具说明不能为空")
        if not isinstance(tool.parameters, type) or not issubclass(tool.parameters, ToolArguments):
            raise TypeError("参数模型必须继承 ToolArguments")
        if not callable(tool.execute):
            raise TypeError("工具执行函数必须可调用")
        self._tools[tool.name] = tool

    def describe(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters.model_json_schema(),
            }
            for tool in self._tools.values()
        ]

    def _prepare(self, name: str, arguments: dict[str, Any]):
        if not isinstance(name, str) or name not in self._tools:
            raise UnknownToolError(f"未知工具: {name}")
        if not isinstance(arguments, dict):
            raise TypeError("工具参数必须是对象")
        tool = self._tools[name]
        # 先按公开描述所用的模型完成校验，再把校验后的值交给工具。
        return tool, tool.parameters.model_validate(arguments)

    def invoke(self, name: str, arguments: dict[str, Any]) -> Any:
        tool, validated = self._prepare(name, arguments)
        if isinstance(tool, AsyncTool):
            raise TypeError("异步工具请通过 invoke_async 调用")
        return tool.execute(validated)

    async def invoke_async(self, name: str, arguments: dict[str, Any], *, remaining_seconds: float) -> Any:
        """循环限制在途等待；这里扣除排队和参数校验耗时，再启动处理函数。"""
        deadline = perf_counter() + remaining_seconds

        def remaining() -> float:
            seconds = deadline - perf_counter()
            if seconds <= 0:
                raise TimeoutError
            return seconds

        def prepare_and_run():
            remaining()
            tool, validated = self._prepare(name, arguments)
            remaining()
            if isinstance(tool, AsyncTool):
                return tool, validated
            try:
                # 同步工具可能阻塞，留在工作线程执行，事件循环仍能按时返回。
                return None, tool.execute(validated)
            except TimeoutError:
                raise
            except Exception:
                raise ToolExecutionError("工具执行失败") from None

        tool, value = await asyncio.to_thread(prepare_and_run)
        budget = remaining()
        if tool is None:
            return value
        try:
            return await tool.execute(value, remaining_seconds=budget)
        except TimeoutError:
            raise
        except Exception:
            raise ToolExecutionError("工具执行失败") from None
