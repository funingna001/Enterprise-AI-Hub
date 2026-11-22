"""Optional Chrome acceptance run. Requires the built frontend, Node and Playwright."""
import json
from pathlib import Path
import subprocess
from threading import Event, Lock, Thread
from time import monotonic, sleep

import uvicorn
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app.db.dependencies import get_session
from app.models import Document, Task, UserAccount, Version
from app.services.document_index import HttpEmbeddings, MysqlIndex
from app.services.document_worker import process_one
from scripts.evaluate_rag import evaluation_workspace

HERE = Path(__file__).resolve().parent


def main():
    with evaluation_workspace() as (app, factory, credentials):
        lock = Lock()
        with factory.begin() as session:
            owner = session.scalar(select(UserAccount).where(UserAccount.username == credentials[0]["username"]))
            owner_id = owner.id
            session.add(Task(title="差旅验收任务", organization_id=owner.organization_id))

        # All fixture sessions share one physical transaction, including the real worker.
        def serialized_session():
            with lock, factory() as session:
                yield session
        app.dependency_overrides[get_session] = serialized_session
        app.mount("/", StaticFiles(directory=HERE.parents[1] / "frontend" / "dist", html=True))
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="error", access_log=False))
        api = Thread(target=server.run, daemon=True)
        stop = Event()
        def work():
            provider = HttpEmbeddings(app.state.settings)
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
                    raise RuntimeError("演示需要空闲的 127.0.0.1:8000")
                sleep(0.05)
            worker.start()
            subprocess.run(["node", str(HERE / "rag_browser_demo.cjs")], input=json.dumps(credentials),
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
