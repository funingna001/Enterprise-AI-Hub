import argparse
import json
import sys

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import DatabaseSettings
from app.db.session import create_database_engine, create_session_factory
from app.db.initialize import SchemaMismatchError, initialize_database
from app.db.seed import DemoSeedConflictError, seed_demo_data


def main(argv: list[str] | None = None) -> int:
    """显式执行检查、初始化或演示工具，不接收任意 SQL 输入。"""
    parser = argparse.ArgumentParser(description="Enterprise AI Hub 数据库工具")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="只执行 SELECT 1 检查连接")
    initialize = commands.add_parser("init", help="只读检查结构；建表已交给迁移工具")
    mode = initialize.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="只检查和预览")
    mode.add_argument("--apply", action="store_true", help="旧入口已停用，改用 scripts.migrate")
    seed = commands.add_parser("seed", help="只补缺失演示记录，不覆盖已有数据")
    seed_mode = seed.add_mutually_exclusive_group(required=True)
    seed_mode.add_argument("--dry-run", action="store_true", help="只预览缺失演示记录")
    seed_mode.add_argument("--apply", action="store_true", help="事务提交缺失演示记录")
    commands.add_parser("query-examples", help="执行只读 ORM 查询示例")
    args = parser.parse_args(argv)

    if args.command == "init" and args.apply:
        print("建表入口已迁移：请使用 python -m scripts.migrate --target dev|test plan，然后 upgrade --apply；已有完整三表先 baseline --apply。", file=sys.stderr)
        return 2

    try:
        settings = DatabaseSettings()
    except ValidationError as error:
        # 仅列出字段名，不输出可能包含密码的输入值或完整异常。
        fields = sorted(
            {f"DB_{item['loc'][0].upper()}" for item in error.errors(include_input=False)}
        )
        print(
            "数据库配置无效，请检查项目根目录 .env 或环境变量：" + ", ".join(fields),
            file=sys.stderr,
        )
        return 2

    engine = None
    try:
        engine = create_database_engine(settings)
        if args.command == "seed":
            summary = seed_demo_data(engine, apply=args.apply)
            print("演示数据操作完成（开发测试数据，不代表认证身份）：")
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        if args.command == "query-examples":
            from scripts.query_examples import build_query_examples

            with create_session_factory(engine)() as session:
                result = build_query_examples(session)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "init":
            missing = initialize_database(engine, apply=args.apply)
            if missing:
                action = "已完成创建" if args.apply else "预览将创建"
                print(f"{action}：{', '.join(missing)}")
            else:
                print("无需创建：三张表已存在且结构兼容。")
            return 0
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
        if result != 1:
            print("数据库响应异常，连接检查未通过。", file=sys.stderr)
            return 1
        print("数据库连接检查通过（SELECT 1）。")
        return 0
    except DemoSeedConflictError as error:
        print(f"演示填充已停止：{error}", file=sys.stderr)
        return 3
    except SchemaMismatchError as error:
        print(f"初始化已停止：{error}", file=sys.stderr)
        return 3
    except SQLAlchemyError as error:
        # 驱动异常可能包含连接信息；终端只显示可操作的概括提示。
        original = getattr(error, "orig", None)
        error_args = getattr(original, "args", ())
        error_code = error_args[0] if error_args else None
        if error_code == 1045:
            message = (
                "数据库连接检查失败（MySQL 1045）：账号认证失败，"
                "请核对 DB_USER、DB_PASSWORD 及账号的主机授权。"
            )
        elif error_code == 1049:
            message = (
                "数据库连接检查失败（MySQL 1049）：目标库不存在，"
                "请核对 DB_NAME；本命令不会自动建库。"
            )
        elif error_code in (1044, 1142):
            message = "数据库权限不足，请核对当前步骤所需授权；未自动修改权限或删除已建表。"
        else:
            message = (
                "数据库连接检查失败，请检查 MySQL 服务、地址、端口、"
                "库名、账号密码及访问权限。"
            )
        print(
            message,
            file=sys.stderr,
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
