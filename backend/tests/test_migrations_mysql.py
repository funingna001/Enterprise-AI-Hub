import os
from pathlib import Path
import shutil

import pytest
from sqlalchemy import inspect, select

from app.db.migrations import BACKEND, inspect_target, migration_config, run_migration
from app.db.testing import create_test_database_engine
from app.models import Department, Employee, Task, TaskComment, TaskHistory

pytestmark = [pytest.mark.mysql, pytest.mark.skipif(os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="迁移演练需要显式启用独立 MySQL 测试库")]


def test_mysql_versioned_upgrade_downgrade_restores_structure_and_records(test_database_settings, tmp_path):
    engine = create_test_database_engine(test_database_settings)
    probe = tmp_path / "migrations"
    shutil.copytree(BACKEND / "migrations", probe)
    shutil.copyfile(Path(__file__).parent / "migration_fixtures" / "0002_probe_index.py", probe / "versions" / "0002_probe_index.py")

    def snapshot():
        with engine.connect() as connection:
            return {model.__tablename__: connection.execute(select(model.__table__).order_by(model.id)).all()
                    for model in (Department, Employee, Task, TaskComment, TaskHistory)}

    try:
        with engine.connect() as connection:
            initial = inspect_target(connection, migration_config())
        assert initial["current"] == ["0007_agent_proposals"], "请先通过独立测试库迁移升至知识问答版本"
        before = snapshot()
        try:
            upgraded = run_migration(engine, "upgrade", target="test", apply=True, script_location=probe)
            assert upgraded["current"] == ["0008_probe_index"]
            with engine.connect() as connection:
                assert "ix_eah_migration_probe" in {index["name"] for index in inspect(connection).get_indexes("tasks")}
        finally:
            restored = run_migration(engine, "downgrade", target="test", revision="0007_agent_proposals", apply=True, script_location=probe)
        assert restored["current"] == ["0007_agent_proposals"]
        with engine.connect() as connection:
            assert "ix_eah_migration_probe" not in {index["name"] for index in inspect(connection).get_indexes("tasks")}
        assert snapshot() == before
    finally:
        engine.dispose()
