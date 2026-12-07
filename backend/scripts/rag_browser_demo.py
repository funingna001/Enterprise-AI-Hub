"""Browser regression on a rolled-back MySQL fixture and a built frontend."""
import argparse
import asyncio
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
from threading import Event, Lock, Thread
from time import monotonic, sleep
from unittest.mock import patch

import uvicorn
from agentcore import ChatCompletionsAdapter, ToolCall
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app.models import Document, Task, UserAccount, Version
from app.services.rag_retrieval import extract
from app.services.document_index import HttpEmbeddings, MysqlIndex
from app.services.document_worker import process_one
from scripts.evaluate_rag import evaluation_workspace

HERE = Path(__file__).resolve().parent


class FixtureEmbeddings:
    """Fixed vectors for UI assertions. This fixture does not measure model quality."""
    model = "browser-fixture-v1"
    dimension = 2

    def embed(self, texts):
        return [[1.0, 0.0] if "报销" in text else [0.0, 1.0] for text in texts]


async def fixture_chat(self, messages, tools, *, remaining_seconds):
    if len(messages) == 1:
        if [tool["name"] for tool in tools] == ["propose_task_create"]:
            return (ToolCall("fixture-preview", "propose_task_create", {"title": "核对报销制度", "priority": "high"}),)
        assert [tool["name"] for tool in tools] == ["knowledge_search"]
        return (ToolCall("fixture-knowledge", "knowledge_search", {}),)
    return "查询已完成"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--real-model", action="store_true", help="使用后端配置的真实模型")
    parser.add_argument("--channel", choices=["chrome", "chromium"], default="chrome")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dist", type=Path, default=HERE.parents[1] / "frontend" / "dist")
    args = parser.parse_args()
    provider = FixtureEmbeddings()
    with evaluation_workspace() as (app, factory, credentials), ExitStack() as fixtures:
        if args.real_model:
            provider = HttpEmbeddings(app.state.settings)
        else:
            fixtures.enter_context(patch("app.services.rag.HttpEmbeddings", return_value=provider))
            fixtures.enter_context(patch.object(ChatCompletionsAdapter, "complete", fixture_chat))
            fixtures.enter_context(patch("app.services.rag_chat.generate",
                                         side_effect=lambda settings, question, context, usage: extract(question, context)))
            app.state.settings = app.state.settings.model_copy(update={
                "rag_chat_model": "fixture", "rag_chat_url": "http://fixture.invalid", "rag_min_score": 0.55,
                "rag_top_k": 5, "rag_context_chars": 4000,
            })
        lock = Lock()
        with factory.begin() as session:
            owner = session.scalar(select(UserAccount).where(UserAccount.username == credentials[0]["username"]))
            owner_id = owner.id
            session.add(Task(title="差旅验收任务", organization_id=owner.organization_id))

        # Serialize the full ASGI lifecycle, including background Agent work, with
        # the index worker. All fixture sessions share one physical connection.
        async def serialized_app(scope, receive, send):
            if scope["type"] != "http":
                return await app(scope, receive, send)
            await asyncio.to_thread(lock.acquire)
            try:
                await app(scope, receive, send)
            finally:
                lock.release()

        app.state.database.factory = factory
        app.mount("/", StaticFiles(directory=args.dist, html=True))
        server = uvicorn.Server(uvicorn.Config(serialized_app, host="127.0.0.1", port=args.port, log_level="error", access_log=False))
        api = Thread(target=server.run, daemon=True)
        stop = Event()
        def work():
            while not stop.wait(0.25):
                with lock:
                    with factory.begin() as session:
                        document_id = session.scalar(select(Document.id).join(Version, Version.document_id == Document.id)
                                                     .where(Document.owner_id == owner_id, Version.state == "pending"))
                    if document_id:
                        process_one(factory, provider, MysqlIndex(), document_id=document_id)
        worker = Thread(target=work, daemon=True)
        api.start()
        try:
            deadline = monotonic() + 10
            while not server.started:
                if not api.is_alive() or monotonic() > deadline:
                    raise RuntimeError(f"演示需要空闲的 127.0.0.1:{args.port}")
                sleep(0.05)
            worker.start()
            subprocess.run(["node", str(HERE / "rag_browser_demo.cjs"), args.channel,
                            "live" if args.real_model else "fixture", f"http://127.0.0.1:{args.port}"], input=json.dumps(credentials),
                           text=True, check=True, timeout=180)
        finally:
            stop.set()
            server.should_exit = True
            api.join()
            if worker.ident:
                worker.join()
        print("浏览器验收通过，退出测试事务后回滚演示数据。")


if __name__ == "__main__":
    main()
