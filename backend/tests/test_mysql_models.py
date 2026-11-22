import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.testing import create_test_database_engine
from app.db.initialize import initialize_database
from app.models import Department, Employee, Task

pytestmark = [
    pytest.mark.mysql,
    pytest.mark.skipif(os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="真实 MySQL 测试需显式启用"),
]


@pytest.fixture
def engine(test_database_settings):
    """仅验证已兼容的现有三表，不在测试中建表或删表。"""
    settings = test_database_settings
    database_engine = create_test_database_engine(settings)
    try:
        assert initialize_database(database_engine) == [], "请先执行 scripts.migrate --target test upgrade --apply"
        yield database_engine
    finally:
        database_engine.dispose()


@pytest.fixture
def connection(engine):
    # 所有测试写入放入事务，结束后回滚，不留下演示或测试记录。
    with engine.connect() as database_connection:
        transaction = database_connection.begin()
        try:
            yield database_connection
        finally:
            transaction.rollback()


def test_mysql_relationships_and_task_defaults(connection) -> None:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        department = Department(organization_id=1, name="[测试回滚]" + uuid4().hex)
        employee = Employee(name="[测试回滚]员工", department=department)
        session.add(employee)
        session.flush()
        task = Task(organization_id=1, department_id=department.id, assignee_id=employee.id,
                    title="[测试回滚]已分配任务")
        unassigned = Task(organization_id=1, title="[测试回滚]待分配任务")
        session.add_all([task, unassigned])
        session.flush()
        session.expire_all()
        assert task.assignee.department.id == department.id
        assert unassigned.assignee_id is None
        assert unassigned.status == "todo"
        assert unassigned.priority == "medium"
        assert unassigned.due_date is None
        assert abs((datetime.now(timezone.utc).replace(tzinfo=None) - unassigned.created_at).total_seconds()) < 10


@pytest.mark.parametrize(("values", "expected_code"), [
    ({"title": "非法状态", "status": "blocked"}, 3819),
    ({"title": "大小写非法", "status": "DONE"}, 3819),
    ({"title": "非法优先级", "priority": "urgent"}, 3819),
    ({"title": "   "}, 3819),
    ({"title": None}, 1048),
    ({"title": "非法负责人", "assignee_id": -2147483000}, 1452),
])
def test_mysql_rejects_invalid_tasks(connection, values, expected_code) -> None:
    # CHECK 在当前驱动中归为 OperationalError，校验具体错误码避免误判。
    with pytest.raises(DBAPIError) as captured:
        with connection.begin_nested():
            if values.get("assignee_id") is not None:
                department = connection.execute(insert(Department).values(organization_id=1, name=uuid4().hex))
                values = {**values, "department_id": department.inserted_primary_key[0]}
            connection.execute(insert(Task).values(organization_id=1, **values))
    # MySQL 可用 1216 或 1452 表示父记录不存在，均不接受其他错误冒充。
    allowed_codes = {1216, 1452} if expected_code == 1452 else {expected_code}
    assert captured.value.orig.args[0] in allowed_codes


@pytest.mark.parametrize("department_id", [None, -2147483000])
def test_mysql_requires_valid_employee_department(connection, department_id) -> None:
    with pytest.raises(DBAPIError) as captured:
        with connection.begin_nested():
            connection.execute(insert(Employee).values(organization_id=1, name="[测试回滚]员工", department_id=department_id))
    allowed_codes = {1048} if department_id is None else {1216, 1452}
    assert captured.value.orig.args[0] in allowed_codes


def test_mysql_rollback_leaves_no_task_record(engine) -> None:
    title = "[测试回滚]" + uuid4().hex
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(insert(Task).values(organization_id=1, title=title))
        transaction.rollback()
        assert connection.execute(select(func.count()).select_from(Task).where(Task.title == title)).scalar_one() == 0
