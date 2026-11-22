import argparse
import json
import sys

from alembic.script import ScriptDirectory
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from alembic.util.exc import CommandError

from app.core.config import DatabaseSettings
from app.db.initialize import SchemaMismatchError
from app.db.migrations import MigrationSafetyError, migration_config, preview_sql, run_migration
from app.db.session import create_database_engine
from app.db.testing import TestDatabaseSafetyError, create_test_database_engine, get_test_database_settings


def main(argv=None):
    parser = argparse.ArgumentParser(description="安全数据库迁移；不建库、不创建账号")
    parser.add_argument("--target", choices=("dev", "test"), required=True)
    parser.add_argument("operation", choices=("status", "plan", "history", "sql", "baseline", "upgrade", "downgrade"))
    parser.add_argument("--revision", default="head")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    engine = None
    try:
        if args.operation == "history":
            for item in reversed(list(ScriptDirectory.from_config(migration_config()).walk_revisions())):
                print(f"{item.down_revision or 'base'} -> {item.revision}: {item.doc}")
            return 0
        if args.operation == "sql":
            preview_sql(args.revision)
            return 0
        if args.operation in {"baseline", "upgrade", "downgrade"} and not args.apply:
            raise MigrationSafetyError("请先 plan；确认写入后显式添加 --apply。")
        if args.operation == "downgrade" and args.revision == "head":
            raise MigrationSafetyError("回退必须通过 --revision 明确指定目标版本。")
        if args.target == "test":
            engine = create_test_database_engine(get_test_database_settings())
        else:
            engine = create_database_engine(DatabaseSettings())
        result = run_migration(engine, args.operation, target=args.target, revision=args.revision, apply=args.apply)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ValidationError:
        print("开发库配置无效，请核对本地 DB_* 字段；未输出配置值。", file=sys.stderr)
        return 2
    except (MigrationSafetyError, TestDatabaseSafetyError, SchemaMismatchError) as error:
        print(f"迁移已停止：{error}", file=sys.stderr)
        return 3
    except (SQLAlchemyError, CommandError) as error:
        error_args = getattr(getattr(error, "orig", None), "args", ())
        code = error_args[0] if error_args else None
        prefix = "TEST_DB_" if args.target == "test" else "DB_"
        if code == 1045:
            message = f"迁移连接失败（MySQL 1045）：账号认证失败，请核对 {prefix}USER、{prefix}PASSWORD 与数据库账号 Host；未输出密码。"
        elif code == 1049:
            message = f"迁移连接失败（MySQL 1049）：目标库不存在，请核对 {prefix}NAME；程序不会自动建库。"
        elif code in (1044, 1142, 1143):
            message = "迁移失败：当前账号权限不足，请核对本阶段最小授权；未自动扩权。"
        else:
            message = "迁移失败：请检查数据库可达性、权限或版本；MySQL DDL 可能已部分生效，请先运行 status/plan，勿盲目重试。"
        print(message, file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
