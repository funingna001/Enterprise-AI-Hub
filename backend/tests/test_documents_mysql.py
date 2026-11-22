from contextlib import contextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.core.security import utc_now
from app.models.document import Document, Version, Chunk, Vector
from app.services.authorization import Actor
from app.services.document_index import MysqlIndex, ProcessingError
from app.services.document_worker import process_one
from test_identity_mysql import database, login
from alembic.script import ScriptDirectory
from unittest.mock import Mock, patch
from app.db.migrations import migration_config, MigrationSafetyError

pytestmark = pytest.mark.mysql


class TestVectors:
    model = "test-only"
    dimension = 2
    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


def test_document_lifecycle(database):
    app, session_factory, accounts, _, departments, _ = database
    class Factory:
        @staticmethod
        @contextmanager
        def begin():
            with session_factory() as session, session.begin():
                yield session
    index = MysqlIndex()
    provider = TestVectors()
    actor = Actor(accounts["lead"].id, accounts["lead"].organization_id, "department_lead",
                  accounts["lead"].employee_id, departments[0].id)
    with TestClient(app) as owner, TestClient(app) as lead, TestClient(app) as other:
        login(owner, accounts["employee"])
        login(lead, accounts["lead"])
        login(other, accounts["other"])
        def upload(path, data, name="知识.md", scope="department"):
            return owner.post(path, params={"filename": name, "scope": scope}, content=data)
        created = upload("/documents", b"# Heading\n\nFirst")
        assert created.status_code == 201, created.text
        did = created.json()["id"]
        path = f"/documents/{did}"
        vid = created.json()["versions"][0]["id"]
        # Run the actual revision guard on this fixture's isolated connection;
        # DDL is mocked so even a broken guard cannot drop shared test tables.
        revision = ScriptDirectory.from_config(migration_config()).get_revision("0004_knowledge_documents").module
        with Factory.begin() as s, patch.object(revision, "op", Mock()) as operations:
            operations.get_bind.return_value = s.connection()
            with pytest.raises(MigrationSafetyError, match="知识文档"):
                revision.downgrade()
            operations.drop_table.assert_not_called()
        assert lead.get(path).status_code == 200 and other.get(path).status_code == 404
        assert other.get(path+"/versions/1/download").status_code == 404
        assert owner.get(path+"/versions/1/download").content == b"# Heading\n\nFirst"
        assert upload(path+"/versions", b"bad", "a.pdf").status_code == 415
        assert upload(path+"/versions", b"x" * (2 * 1024 * 1024 + 1)).status_code == 413
        # Select only this transaction's fixture work.
        def work():
            return process_one(Factory, provider, index, document_id=did)
        with Factory.begin() as s:
            row = s.get(Version, vid)
            row.state, row.lease, row.expires = "processing", uuid4().hex, utc_now()-timedelta(seconds=1)
        assert work() and not work()
        assert lead.get(path).json()["active_number"] == 1
        # Verify the previous collaboration revision still refuses a lossy downgrade.
        task = lead.get("/tasks").json()[0]
        assert lead.post(f"/tasks/{task['id']}/comments", json={"body": "回退保护"}).status_code == 201
        previous = ScriptDirectory.from_config(migration_config()).get_revision("0003_task_collaboration").module
        with Factory.begin() as s, patch.object(previous, "op", Mock()) as operations:
            operations.get_bind.return_value = s.connection()
            with pytest.raises(MigrationSafetyError, match="任务协作数据"):
                previous.downgrade()
            operations.drop_table.assert_not_called()

        def visible_ids():
            with Factory.begin() as s:
                return [r.Chunk.id for r in s.execute(index.visible_entries(actor).where(Document.id == did))]
        ids = visible_ids()
        assert len(ids) == len(set(ids)) == 2
        assert upload(path+"/versions", b"  ").status_code == 201
        assert work()
        failed = owner.get(path).json()
        assert failed["versions"][0]["state"] == "failed" and failed["active_number"] == 1
        assert upload(path+"/versions", b"new").status_code == 201
        original = provider.embed
        def fail(texts):
            raise ProcessingError("模拟服务不可用")
        provider.embed = fail
        assert work()
        assert owner.post(path+"/versions/3/retry").status_code == 200
        # A second worker takes over the expired lease while the first has a batch in flight.
        def reclaim(texts):
            with Factory.begin() as s:
                pending = s.scalar(select(Version).where(Version.document_id == did, Version.number == 3))
                pending.expires = utc_now() - timedelta(seconds=1)
            provider.embed = original
            assert work()
            return original(texts)
        provider.embed = reclaim
        assert work() and len(visible_ids()) == 1
        assert owner.get(path).json()["active_number"] == 3
        assert owner.patch(path, json={"scope": "private"}).status_code == 200
        assert not visible_ids() and lead.get(path).status_code == 404
        assert upload(path+"/versions", b"delete during embedding").status_code == 201
        def delete_during_processing(texts):
            assert owner.delete(path).status_code == 204
            return original(texts)
        provider.embed = delete_during_processing
        assert work() and owner.get(path).status_code == 404
        with Factory.begin() as s:
            assert not s.scalar(select(Version.id).where(Version.document_id == did))
            assert not s.scalar(select(Vector.id).where(Vector.chunk_id.in_(ids)))
