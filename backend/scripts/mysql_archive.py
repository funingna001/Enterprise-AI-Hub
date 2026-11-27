"""Back up the application's MySQL schema, or verify a restore on a fresh server.

Run on an operator host with Python 3.11+. Stop writers and DDL for the manifest
and the dump to describe the same snapshot. Archives contain sensitive data.
"""
import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def identifier(name):
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", name):
        raise ValueError("Unexpected MySQL identifier")
    return name


class Client:
    def __init__(self, database, *, defaults_file=None, container=None):
        self.database = identifier(database)
        self.defaults_file = defaults_file
        self.container = container

    def run(self, program, options, *, stdin=None, stdout=None):
        if self.container:
            # Container credentials come from the MySQL entrypoint environment.
            args = ["docker", "exec", "-i", self.container, "sh", "-ec",
                    'export MYSQL_PWD="$MYSQL_PASSWORD"; exec "$@" --user="$MYSQL_USER" "$MYSQL_DATABASE"',
                    "sh", program, "--no-defaults", *options]
        else:
            args = [program, f"--defaults-file={self.defaults_file.resolve()}", *options, self.database]
        result = subprocess.run(args, stdin=stdin, stdout=stdout or subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            # mysql diagnostics can echo the data in the failing INSERT.
            raise RuntimeError(f"{program} exited with code {result.returncode}; check database access and target state")
        return result.stdout

    def query(self, sql):
        return self.run("mysql", ["--batch", "--raw", "--skip-column-names", "--execute", sql]).decode().splitlines()

    def identity(self):
        [row] = self.query("SELECT DATABASE(), @@server_uuid")
        actual, server = row.split("\t")
        if actual != self.database:
            raise ValueError("Connected database differs from requested database")
        return server


def inventory(client):
    tables = [identifier(name) for name in client.query("SHOW TABLES")]
    if "alembic_version" not in tables:
        raise ValueError("Missing application migration table")
    counts = client.query(" UNION ALL ".join(
        f"SELECT '{name}', COUNT(*) FROM `{name}`" for name in sorted(tables)))
    originals = hashlib.sha256()
    if "document_versions" in tables:
        for row in client.query("SELECT id, checksum, SHA2(original, 256), size, OCTET_LENGTH(original) "
                                "FROM document_versions ORDER BY id"):
            version, expected, actual, size, length = row.split("\t")
            if expected != actual or size != length:
                raise ValueError("Document checksum or length mismatch")
            originals.update(f"{version} {actual} {length}\n".encode())
    return {"revision": client.query("SELECT version_num FROM alembic_version ORDER BY version_num"),
            "counts": {name: int(count) for name, count in (row.split("\t") for row in counts)},
            "originals_sha256": originals.hexdigest()}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def backup(client, dest):
    server = client.identity()
    before = inventory(client)
    dest.mkdir(parents=True, exist_ok=False)
    dump = dest / "database.sql"
    with dump.open("xb") as output:
        client.run("mysqldump", ["--single-transaction", "--quick", "--hex-blob", "--no-tablespaces",
                                 "--set-gtid-purged=OFF", "--skip-add-drop-table", "--skip-add-locks",
                                 "--default-character-set=utf8mb4"], stdout=output)
    if inventory(client) != before:
        raise RuntimeError("Inventory changed during backup; repeat with writers stopped in a fresh directory")
    manifest = {"format": 1, "created_utc": datetime.now(timezone.utc).isoformat(), "database": client.database,
                "source_server_uuid": server, "sql_sha256": sha256(dump), "inventory": before}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return before


def restore(client, src):
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    if manifest["format"] != 1 or sha256(src / "database.sql") != manifest["sql_sha256"]:
        raise ValueError("Incomplete or damaged archive")
    if not client.database.endswith("_restore_test") or client.identity() == manifest["source_server_uuid"]:
        raise ValueError("Restore requires a separate MySQL instance and a database ending in _restore_test")
    if client.query("SHOW TABLES"):
        raise ValueError("Restore requires an empty dedicated database")
    with (src / "database.sql").open("rb") as stream:
        client.run("mysql", ["--binary-mode", "--default-character-set=utf8mb4"], stdin=stream)
    observed = inventory(client)
    if observed != manifest["inventory"]:
        raise ValueError("Restored inventory differs from backup manifest")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "restore"))
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--database", required=True)
    connection = parser.add_mutually_exclusive_group(required=True)
    connection.add_argument("--container", help="Official MySQL container name or ID")
    connection.add_argument("--defaults-file", type=Path, help="Private MySQL [client] option file")
    args = parser.parse_args()
    client = Client(args.database, defaults_file=args.defaults_file, container=args.container)
    try:
        result = (backup if args.operation == "backup" else restore)(client, args.directory)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(1, f"Archive operation stopped: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
