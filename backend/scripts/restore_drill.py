"""Exercise backup, recovery and citation access using two temporary MySQL 8 servers."""
import hashlib
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pymysql
from fastapi.testclient import TestClient

from app.core.config import TestDatabaseSettings
from app.core.security import hash_password
from app.db.migrations import run_migration
from app.db.testing import create_test_database_engine
from app.db.session import create_session_factory
from app.main import create_app
from app.models import Organization, UserAccount
from app.services import rag
from app.services.document_index import MysqlIndex
from app.services.document_worker import process_one
from scripts.mysql_archive import Client, backup, restore


class DrillEmbedding:
    model = "restore-drill-fixture"
    dimension = 2

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


@contextmanager
def mysql_server(directory, database):
    directory.mkdir()
    data = directory / "data"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    password = secrets.token_hex(24)
    options = directory / "client.cnf"
    options.write_text(f"[client]\nhost=127.0.0.1\nprotocol=TCP\nport={port}\nuser=root\npassword={password}\n",
                       encoding="ascii")
    startup = directory / "init.sql"
    startup.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{password}';\n"
                       f"CREATE DATABASE {database} CHARACTER SET utf8mb4;\n", encoding="ascii")
    for private_file in (options, startup):
        private_file.chmod(0o600)
    base = ["mysqld", "--no-defaults", f"--datadir={data}", f"--log-error={directory / 'mysql.log'}"]
    # Initialization uses only the new data directory; the startup SQL sets the
    # random password before the real server accepts connections on loopback.
    subprocess.run([*base, "--initialize-insecure"], check=True, timeout=120, stdout=subprocess.DEVNULL)
    proc = subprocess.Popen([*base, f"--init-file={startup}", "--bind-address=127.0.0.1",
                             f"--port={port}", "--mysqlx=OFF", "--skip-log-bin",
                             f"--socket={directory / 'mysql.sock'}"],
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    engine = None
    try:
        for _ in range(200):
            if proc.poll() is not None:
                raise RuntimeError("Isolated MySQL stopped during startup")
            try:
                conn = pymysql.connect(host="127.0.0.1", port=port, user="root", password=password,
                                       database=database, connect_timeout=1)
                conn.close()
                break
            except pymysql.MySQLError:
                time.sleep(.15)
        else:
            raise RuntimeError("Isolated MySQL startup timeout")
        startup.unlink()
        settings = TestDatabaseSettings(_env_file=None, host="127.0.0.1", port=port, name=database,
                                        user="root", password=password)
        engine = create_test_database_engine(settings)
        yield Client(database, defaults_file=options), engine
    finally:
        if engine is not None:
            engine.dispose()
        if proc.poll() is None:
            try:
                subprocess.run(["mysqladmin", f"--defaults-file={options}", "shutdown"],
                               check=True, timeout=30, stderr=subprocess.PIPE)
                proc.wait(timeout=30)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


def api(engine):
    app = create_app()
    db = app.state.database
    db.engine, db.factory = engine, create_session_factory(engine)
    # Explicit settings isolate this synthetic fixture from configured providers.
    app.state.settings.rag_chat_model = ""
    app.state.settings.rag_chat_url = None
    return TestClient(app, base_url="https://testserver"), db.factory


def login(client, credentials):
    response = client.post("/auth/login", json=credentials)
    response.raise_for_status()
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def ask(client, question):
    with patch.object(rag, "HttpEmbeddings", return_value=DrillEmbedding()):
        response = client.post("/rag/questions", json={"question": question, "request_id": str(uuid4())})
    response.raise_for_status()
    answer = response.json()
    if answer["status"] != "answered" or len(answer["citations"]) != 1:
        raise RuntimeError("Expected one citation")
    return answer


def run(root):
    archive = root / "archive"
    credentials = {"username": "restore_operator", "password": secrets.token_urlsafe(24)}
    body = "差旅报销提交期限为返程后七天。".encode()
    question = "差旅报销提交期限"
    with mysql_server(root / "source", "hub_archive_source_test") as (src, engine):
        run_migration(engine, "upgrade", target="test", apply=True)
        client, factory = api(engine)
        with factory.begin() as session:
            org = Organization(slug="restore", name="恢复演练")
            session.add(org)
            session.flush()
            session.add(UserAccount(organization_id=org.id, username=credentials["username"],
                                    password_hash=hash_password(credentials["password"]),
                                    role="org_admin", active=True))
        with client:
            login(client, credentials)
            upload = client.post("/documents", params={"filename": "policy.txt"}, content=body)
            upload.raise_for_status()
            doc_id = upload.json()["id"]
            process_one(factory, DrillEmbedding(), MysqlIndex(), document_id=doc_id)
            expected = ask(client, question)
        started = time.monotonic()
        original = backup(src, archive)
        backup_ms = round((time.monotonic() - started) * 1000)
    with mysql_server(root / "target", "hub_archive_restore_test") as (dst, engine):
        started = time.monotonic()
        observed = restore(dst, archive)
        restore_ms = round((time.monotonic() - started) * 1000)
        if original != observed:
            raise RuntimeError("Database inventory differs")
        state = run_migration(engine, "status", target="test")
        if state["missing"] or state["current"] != [state["head"]]:
            raise RuntimeError("Incomplete restored database schema")
        client, _ = api(engine)
        with client:
            login(client, credentials)
            download = client.get(f"/documents/{doc_id}/versions/1/download")
            download.raise_for_status()
            citation = expected["citations"][0]
            source = client.get(f"/documents/{doc_id}/versions/{citation['version']}/chunks/{citation['ordinal']}")
            source.raise_for_status()
            if (download.content != body or source.json()["text"] != citation["text"]
                    or ask(client, question) != expected):
                raise RuntimeError("Restored file, citation or retrieved answer differs")
        return {"mysql": dst.query("SELECT VERSION()")[0], "tables": len(observed["counts"]),
                "rows_at_restore": sum(observed["counts"].values()), "revision": state["head"],
                "file_sha256": hashlib.sha256(body).hexdigest(), "file_bytes": len(body),
                "backup_ms": backup_ms, "restore_ms": restore_ms,
                "download_status": download.status_code, "source_status": source.status_code, "same_answer": True}


if __name__ == "__main__":
    if os.name != "nt" and os.geteuid() == 0:
        raise SystemExit("Run as an unprivileged operator. mysqld refuses to start as root.")
    with tempfile.TemporaryDirectory(prefix="hub-restore-") as scratch:
        print(json.dumps(run(Path(scratch)), indent=2))
