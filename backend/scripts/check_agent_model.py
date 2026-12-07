"""用后端配置运行一次 AgentCore 选工具验收，仅打印脱敏摘要。"""

import asyncio
import json

import httpx
from agentcore import ChatCompletionsAdapter, ModelError, create_example_registry
from app.core.config import Settings


async def check() -> dict:
    settings = Settings()
    if not settings.rag_chat_url or not settings.rag_chat_model:
        return {"status": "unconfigured"}

    registry = create_example_registry()
    messages = [{"role": "user", "content": "请使用 text_length 工具统计“任务十一”的长度。"}]
    async with httpx.AsyncClient() as client:
        adapter = ChatCompletionsAdapter(
            client, url=str(settings.rag_chat_url), model=settings.rag_chat_model,
            api_key=settings.rag_chat_key, timeout_seconds=settings.rag_chat_timeout,
        )
        try:
            reply = await adapter.complete(messages, registry.describe(), remaining_seconds=30)
        except ModelError as error:
            return {"status": "error", "category": type(error).__name__}
    if isinstance(reply, str):
        return {"status": "final_text"}
    # 只记录与固定验收样例的匹配情况，模型返回的自由文本、编号和原始参数不写入记录。
    matches_example = (
        len(reply) == 1
        and reply[0].name == "text_length"
        and reply[0].arguments == {"text": "任务十一"}
    )
    return {"status": "tool_calls", "count": len(reply), "matches_example": matches_example}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(check())))
