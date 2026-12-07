"""独立运行 AgentCore。模型配置沿用 RAG_CHAT_*，进程环境优先于工作目录的 .env。"""

import argparse
import asyncio
from dataclasses import asdict
import json
import os

from dotenv import dotenv_values
import httpx
from pydantic import SecretStr

from .chat import ChatCompletionsAdapter
from .examples import create_example_registry
from .runner import run_agent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="agentcore")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="调用模型、执行只读工具并打印运行轨迹")
    run.add_argument("question")
    run.add_argument("--timeout-seconds", type=float, default=90)
    run.add_argument("--max-steps", type=int, default=8)
    args = parser.parse_args(argv)
    config = {**dotenv_values(".env"), **os.environ}
    if not config.get("RAG_CHAT_URL") or not config.get("RAG_CHAT_MODEL"):
        parser.error("请设置 RAG_CHAT_URL 和 RAG_CHAT_MODEL")
    try:
        request_timeout = float(config.get("RAG_CHAT_TIMEOUT", "30"))
    except (ValueError, TypeError):
        parser.error("RAG_CHAT_TIMEOUT 必须为秒数")

    async def execute():
        async with httpx.AsyncClient() as client:
            key = config.get("RAG_CHAT_KEY")
            model = ChatCompletionsAdapter(
                client, url=config["RAG_CHAT_URL"], model=config["RAG_CHAT_MODEL"],
                api_key=SecretStr(key) if key else None, timeout_seconds=request_timeout,
            )
            return await run_agent(args.question, model, create_example_registry(),
                                   max_steps=args.max_steps, timeout_seconds=args.timeout_seconds)

    try:
        result = asyncio.run(execute())
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0 if result.state == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
