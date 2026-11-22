"""Local bootstrap command; credential input goes through the terminal only."""
import argparse
from getpass import GetPassWarning, getpass
import sys
import warnings

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import DatabaseSettings
from app.core.security import hash_password
from app.db.initialize import SchemaMismatchError
from app.db.migrations import MigrationSafetyError, run_migration
from app.db.session import create_database_engine
from app.db.testing import TestDatabaseSafetyError, create_test_database_engine
from app.models import Organization, UserAccount
from app.schemas.identity import AccountCreate, Username


def bootstrap(session, slug, name, payload):
    with session.begin():
        organization = session.scalar(select(Organization).where(Organization.slug == slug).with_for_update())
        if organization is None:
            if name is None:
                raise ValueError("组织不存在。创建组织时须显式提供 --new-organization-name。")
            organization = Organization(slug=slug, name=name)
            session.add(organization)
            session.flush()
        elif name is not None:
            raise ValueError("组织已存在，未修改其名称。")
        if session.scalar(select(UserAccount.id).where(
            UserAccount.organization_id == organization.id,
            UserAccount.role == "org_admin", UserAccount.active.is_(True),
        ).limit(1).with_for_update()) is not None:
            raise ValueError("该组织已有有效管理员，请通过此账号管理后续用户。")
        session.add(UserAccount(
            organization_id=organization.id, username=payload.username, role="org_admin",
            active=True, password_hash=hash_password(payload.password.get_secret_value()),
        ))


def main(argv=None):
    parser = argparse.ArgumentParser(description="创建本地组织的首个管理员")
    parser.add_argument("--target", choices=("dev", "test"), required=True)
    parser.add_argument("--organization", default="initial")
    parser.add_argument("--new-organization-name")
    parser.add_argument("--username", required=True)
    parser.add_argument("--apply", action="store_true", required=True)
    args = parser.parse_args(argv)
    engine = None
    try:
        slug = args.organization.strip().lower()
        name = args.new_organization_name
        if name is not None and not 1 <= len(name.strip()) <= 100:
            raise ValueError("组织名称须为 1 至 100 个字符。")
        slug = TypeAdapter(Username).validate_python(slug)
        engine = create_test_database_engine() if args.target == "test" else create_database_engine(DatabaseSettings())
        state = run_migration(engine, "status", target=args.target)
        if state["current"] != [state["head"]] or state["missing"]:
            raise ValueError("请先完成数据库迁移。")
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("管理员密码（12–128 字符，不回显）：")
            confirmation = getpass("确认密码：")
        if password != confirmation:
            raise ValueError("两次密码不一致。")
        payload = AccountCreate(username=args.username, password=password, role="org_admin")
        with Session(engine) as session:
            bootstrap(session, slug, name.strip() if name else None, payload)
        print("组织管理员已创建。")
        return 0
    except ValidationError:
        print("用户名、组织标识、密码或本地数据库配置不符合要求。", file=sys.stderr)
    except (GetPassWarning, EOFError, KeyboardInterrupt):
        print("需要能够隐藏密码的交互式终端，操作已取消。", file=sys.stderr)
    except (TestDatabaseSafetyError, MigrationSafetyError, SchemaMismatchError, ValueError) as error:
        print(str(error), file=sys.stderr)
    except SQLAlchemyError:
        print("账号未确认创建。请检查数据库、用户名是否已存在及最小权限。", file=sys.stderr)
    finally:
        if engine is not None:
            engine.dispose()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
