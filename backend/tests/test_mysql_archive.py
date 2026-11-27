import json
from unittest.mock import Mock

import pytest

from scripts.mysql_archive import inventory, restore, sha256


@pytest.fixture
def archive(tmp_path):
    dump = tmp_path / "database.sql"
    dump.write_bytes(b"example")
    (tmp_path / "manifest.json").write_text(json.dumps({
        "format": 1, "source_server_uuid": "source", "sql_sha256": sha256(dump), "inventory": {}
    }), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(("database", "server", "tables"), [
    ("business_dev", "other", []),
    ("drill_restore_test", "source", []),
    ("drill_restore_test", "other", ["tasks"]),
])
def test_restore_requires_new_isolated_database(archive, database, server, tables):
    client = Mock(database=database)
    client.identity.return_value = server
    client.query.return_value = tables
    with pytest.raises(ValueError):
        restore(client, archive)
    client.run.assert_not_called()


def test_modified_dump_rejected_before_connecting(archive):
    (archive / "database.sql").write_bytes(b"modified")
    client = Mock()
    with pytest.raises(ValueError, match="damaged archive"):
        restore(client, archive)
    client.identity.assert_not_called()
    client.run.assert_not_called()


def test_manifest_refuses_corrupt_original():
    client = Mock()
    client.query.side_effect = [
        ["alembic_version", "document_versions"],
        ["alembic_version\t1", "document_versions\t1"],
        ["12\texpected\tcorrupt\t5\t5"],
    ]
    with pytest.raises(ValueError, match="checksum"):
        inventory(client)
