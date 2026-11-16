import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import DatabaseSettings
from app.db.dependencies import get_session
from app.db.initialize import initialize_database
from app.db.session import create_database_engine
from app.main import create_app
from app.models import Department, Employee, Task


pytestmark = [
    pytest.mark.mysql,
    pytest.mark.skipif(os.environ.get("EAH_RUN_MYSQL_TESTS") != "1", reason="真实 MySQL 测试需显式启用"),
]


@pytest.fixture
def api_mysql():
    settings = DatabaseSettings()
    if not settings.name.endswith(("_dev", "_test")):
        pytest.fail("真实接口测试只允许 _dev 或 _test 开发测试库")
    engine = create_database_engine(settings)
    title = "[接口测试回滚]" + uuid4().hex
    try:
        assert initialize_database(engine) == [], "请先显式初始化三表"
        with engine.connect() as connection:
            transaction = connection.begin()
            # 真实 commit 只释放保存点，测试结束后外层事务整体回滚。
            def override_session():
                with Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
                    yield session

            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                with session.begin():
                    department = Department(name=title)
                    employee = Employee(name=title, department=department)
                    session.add(employee)
                    session.flush()
                    employee_id = employee.id
                    department_id = department.id
            app = create_app()
            app.dependency_overrides[get_session] = override_session
            try:
                with TestClient(app) as client:
                    yield client, title, employee_id, department_id
            finally:
                transaction.rollback()
        # 使用新连接验证 service 的 commit 没有把测试任务持久化。
        with engine.connect() as connection:
            assert connection.scalar(select(func.count()).select_from(Task).where(Task.title == title)) == 0
            assert connection.scalar(select(func.count()).select_from(Employee).where(Employee.name == title)) == 0
            assert connection.scalar(select(func.count()).select_from(Department).where(Department.name == title)) == 0
    finally:
        engine.dispose()


def test_mysql_create_and_read_task(api_mysql):
    client, title, employee_id, _ = api_mysql
    response = client.post("/tasks", json={
        "title": title, "description": "真实 MySQL 接口验证",
        "assignee_id": employee_id, "status": "in_progress", "priority": "high",
        "due_date": "2026-11-20",
    })
    assert response.status_code == 201
    created = response.json()
    assert created["assignee_id"] == employee_id
    assert created["created_at"].endswith("Z")
    assert created["due_date"] == "2026-11-20"
    assert client.get(response.headers["location"]).json() == created
    # 创建后通过分页列表读取同一条真实记录。
    offset = 0
    while True:
        listing = client.get("/tasks", params={"offset": offset, "limit": 100})
        assert listing.status_code == 200
        rows = listing.json()
        if any(row == created for row in rows):
            break
        assert len(rows) == 100, "新创建任务应出现在列表中"
        offset += 100


def test_mysql_lists_match_existing_records(api_mysql):
    client, _, employee_id, department_id = api_mysql
    # 新建测试父记录 ID 可能超过前 100 项，分页遍历查找。
    for path, expected_id in (("departments", department_id), ("employees", employee_id)):
        offset = 0
        found = False
        while True:
            response = client.get(f"/{path}", params={"offset": offset, "limit": 100})
            assert response.status_code == 200
            rows = response.json()
            assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)
            found |= any(row["id"] == expected_id for row in rows)
            if len(rows) < 100:
                break
            offset += 100
        assert found
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_mysql_unassigned_defaults_and_invalid_creation(api_mysql):
    client, title, _, _ = api_mysql
    response = client.post("/tasks", json={"title": title})
    assert response.status_code == 201
    assert response.json()["assignee_id"] is None
    assert response.json()["status"] == "todo"
    assert response.json()["priority"] == "medium"
    for body in (
        {"title": "  "}, {"title": title, "status": "blocked"},
        {"title": title, "priority": "urgent"},
        {"title": title, "assignee_id": 2147483647},
    ):
        assert client.post("/tasks", json=body).status_code == 422
    assert client.get("/tasks/2147483647").status_code == 404
