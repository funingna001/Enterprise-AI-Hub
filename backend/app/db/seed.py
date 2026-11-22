import hashlib

from sqlalchemy import Engine, and_, or_, select, text
from sqlalchemy.orm import Session

from app.db.demo_data import DEMO_PREFIX, DEMO_TABLES
from app.db.initialize import plan_initialization
from app.models import Employee, Organization, Task
from app.models.identity import INITIAL_ORGANIZATION_ID


class DemoSeedConflictError(ValueError):
    """数据归属不明确时停止，不复用、覆盖或删除已有记录。"""


def plan_demo_seed(session: Session) -> dict[str, list[dict]]:
    """完整核对三表的保留主键与标记，全部通过后才允许插入。"""
    if session.new or session.dirty or session.deleted:
        raise DemoSeedConflictError("填充演示数据需要没有待保存改动的新会话。")

    missing = {}
    with session.no_autoflush:
        for model, label_field, records in DEMO_TABLES:
            expected = {record["id"]: record for record in records}
            label_column = getattr(model, label_field)
            candidates = session.scalars(select(model).where(or_(
                model.id.in_(expected),
                and_(model.organization_id == INITIAL_ORGANIZATION_ID,
                     label_column.startswith(DEMO_PREFIX, autoescape=True)),
            ))).all()
            existing_ids = set()
            for candidate in candidates:
                record = expected.get(candidate.id)
                if (record is None or candidate.organization_id != INITIAL_ORGANIZATION_ID
                        or getattr(candidate, label_field) != record[label_field]):
                    raise DemoSeedConflictError(
                        f"{model.__tablename__} 的 ID {candidate.id} 与演示清单冲突；没有覆盖原记录。"
                    )
                existing_ids.add(candidate.id)
            missing[model.__tablename__] = [
                dict(record) for record in records if record["id"] not in existing_ids
            ]
    return missing


def fill_demo_seed(session: Session) -> dict[str, int]:
    """仅添加缺失记录，不提交事务，不修改已有对象的任何字段。"""
    missing = plan_demo_seed(session)
    for model, _, _ in DEMO_TABLES:
        for record in missing[model.__tablename__]:
            attrs = {**record, "organization_id": INITIAL_ORGANIZATION_ID}
            if model is Task and record.get("assignee_id") is not None:
                employee = session.get(Employee, record["assignee_id"])
                attrs["department_id"] = employee.department_id
            session.add(model(**attrs))
        # 先让父表记录进入当前事务，随后写入外键引用。
        session.flush()
    return {name: len(records) for name, records in missing.items()}


def seed_demo_data(engine: Engine, *, apply: bool = False) -> dict:
    """显式填充演示开发库；命名锁串行，单事务提交，异常自动回滚。"""
    database = engine.url.database or ""
    if not database.endswith(("_dev", "_test")):
        raise DemoSeedConflictError("演示填充仅允许名称以 _dev 或 _test 结尾的数据库。")

    with engine.connect() as connection:
        # 与初始化命令共用锁名；提交事务不会释放命名锁，最后显式释放。
        lock_name = "eah_init_" + hashlib.sha256(database.encode()).hexdigest()[:32]
        locked = connection.execute(text("SELECT GET_LOCK(:name, 5)"), {"name": lock_name}).scalar_one()
        if locked != 1:
            raise DemoSeedConflictError("另一个初始化或演示填充正在执行，请稍后重试。")
        try:
            if plan_initialization(connection):
                raise DemoSeedConflictError("业务表不完整，请先显式初始化。")
            # 结束结构检查的只读事务，然后开启独立的数据事务。
            connection.rollback()
            with Session(bind=connection, expire_on_commit=False) as session:
                if apply:
                    with session.begin():
                        if session.get(Organization, INITIAL_ORGANIZATION_ID, with_for_update=True) is None:
                            raise DemoSeedConflictError("初始组织缺失，请先检查迁移。")
                        counts = fill_demo_seed(session)
                else:
                    counts = {name: len(rows) for name, rows in plan_demo_seed(session).items()}
            totals = {model.__tablename__: len(records) for model, _, records in DEMO_TABLES}
            return {
                "mode": "apply" if apply else "dry_run",
                "inserted" if apply else "to_insert": counts,
                "skipped": {name: totals[name] - counts[name] for name in totals},
            }
        finally:
            # 错误或只读预览后不保留事务，再在同一连接释放锁。
            connection.rollback()
            connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})
