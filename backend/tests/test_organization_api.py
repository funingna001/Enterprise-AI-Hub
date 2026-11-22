"""Department/employee HTTP contracts and failures without a database connection."""
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.identity import resolve_actor
from app.services.authorization import Actor
from app.db.dependencies import get_session
from app.main import create_app
from app.models import Department, Employee


@pytest.fixture
def organization_api(monkeypatch):
    monkeypatch.setattr("app.services.audit.record_failure", lambda *args: None)
    session = MagicMock(spec=Session)
    session.get_transaction.return_value = None
    department = Department(id=7, name="研发部")
    employee = Employee(id=11, name="员工甲", department_id=7)

    def lookup(statement):
        expression = statement.column_descriptions[0]["expr"]
        if expression is Department:
            return department
        if expression is Employee:
            return employee
        params = statement.compile().params
        if expression is Department.id and "id_1" in params and "name_1" not in params:
            return 7
        return None

    session.scalar.side_effect = lookup
    session.add.side_effect = lambda row: setattr(row, "id", 23) if isinstance(row, (Department, Employee)) else None
    app = create_app()
    app.dependency_overrides[resolve_actor] = lambda: Actor(1, 1, "org_admin")
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client, session, department, employee


@pytest.mark.parametrize(("path", "expected"), [
    ("/departments/7", {"id": 7, "name": "研发部"}),
    ("/employees/11", {"id": 11, "name": "员工甲", "department_id": 7}),
])
def test_detail_preserves_existing_resource_contract(organization_api, path, expected):
    client, _, _, _ = organization_api
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == expected


@pytest.mark.parametrize(("path", "body", "expected"), [
    ("/departments", {"name": "  产品部  "}, {"id": 23, "name": "产品部"}),
    ("/employees", {"name": "  员工乙  ", "department_id": 7},
     {"id": 23, "name": "员工乙", "department_id": 7}),
])
def test_create_trims_names_and_returns_location_after_commit(organization_api, path, body, expected):
    client, session, _, _ = organization_api
    response = client.post(path, json=body)
    assert response.status_code == 201
    assert response.json() == expected
    assert response.headers["location"] == f"{path}/23"
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize(("path", "body", "expected"), [
    ("/departments/7", {"name": "  平台部  "}, {"id": 7, "name": "平台部"}),
    ("/employees/11", {"name": "  员工新名  "}, {"id": 11, "name": "员工新名", "department_id": 7}),
    ("/employees/11", {"department_id": 9}, {"id": 11, "name": "员工甲", "department_id": 9}),
])
def test_partial_update_preserves_omitted_fields(organization_api, path, body, expected):
    client, session, _, _ = organization_api
    response = client.patch(path, json=body)
    assert response.status_code == 200
    assert response.json() == expected
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize(("path", "record_index"), [("/departments/7", 2), ("/employees/11", 3)])
def test_delete_returns_empty_204_after_commit(organization_api, path, record_index):
    client, session, _, _ = organization_api
    response = client.delete(path)
    assert response.status_code == 204
    assert response.content == b""
    session.delete.assert_called_once_with(organization_api[record_index])
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize(("method", "path", "body"), [
    ("POST", "/departments", {}),
    ("POST", "/departments", {"name": " \t\n "}),
    ("POST", "/departments", {"name": "中" * 101}),
    ("POST", "/departments", {"name": 123}),
    ("POST", "/departments", {"name": "部门", "id": 7}),
    ("PATCH", "/departments/7", {}),
    ("PATCH", "/departments/7", {"name": None}),
    ("PATCH", "/departments/7", {"name": " "}),
    ("PATCH", "/departments/7", {"name": "部门", "employees": []}),
    ("POST", "/employees", {"name": "员工"}),
    ("POST", "/employees", {"name": " ", "department_id": 7}),
    ("POST", "/employees", {"name": "员" * 101, "department_id": 7}),
    ("POST", "/employees", {"name": "员工", "department_id": None}),
    ("POST", "/employees", {"name": "员工", "department_id": True}),
    ("POST", "/employees", {"name": "员工", "department_id": "7"}),
    ("POST", "/employees", {"name": "员工", "department_id": 0}),
    ("POST", "/employees", {"name": "员工", "department_id": 2147483648}),
    ("POST", "/employees", {"name": "员工", "department_id": 7, "id": 11}),
    ("PATCH", "/employees/11", {}),
    ("PATCH", "/employees/11", {"name": None}),
    ("PATCH", "/employees/11", {"department_id": None}),
    ("PATCH", "/employees/11", {"department_id": False}),
    ("PATCH", "/employees/11", {"department_id": "7"}),
    ("PATCH", "/employees/11", {"name": "员工", "unknown": "字段"}),
])
def test_invalid_body_is_rejected_before_business_write(organization_api, method, path, body):
    client, session, _, _ = organization_api
    response = client.request(method, path, json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    session.begin.assert_not_called()
    session.add.assert_not_called()
    session.delete.assert_not_called()


@pytest.mark.parametrize("resource", ["departments", "employees"])
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
@pytest.mark.parametrize("identifier", ["0", "abc", "2147483648"])
def test_invalid_resource_ids_never_reach_service(organization_api, resource, method, identifier):
    client, session, _, _ = organization_api
    response = client.request(method, f"/{resource}/{identifier}", **({"json": {"name": "新名称"}} if method == "PATCH" else {}))
    assert response.status_code == 422
    session.scalar.assert_not_called()
    session.begin.assert_not_called()


@pytest.mark.parametrize(("resource", "detail"), [("departments", "部门不存在"), ("employees", "员工不存在")])
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_resource_has_safe_404(organization_api, resource, detail, method):
    client, session, _, _ = organization_api
    session.scalar.side_effect = None
    session.scalar.return_value = None
    response = client.request(method, f"/{resource}/2147483647", **({"json": {"name": "新名称"}} if method == "PATCH" else {}))
    assert response.status_code == 404
    assert response.json() == {"detail": detail}
    session.flush.assert_not_called()
    session.delete.assert_not_called()


@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_missing_department_reference_is_422_without_write(organization_api, method):
    client, session, _, employee = organization_api
    session.scalar.side_effect = lambda stmt: employee if stmt.column_descriptions[0]["expr"] is Employee else None
    response = client.request(method, "/employees" if method == "POST" else "/employees/11", json={"name": "员工", "department_id": 999})
    assert response.status_code == 422
    assert response.json() == {"detail": "所属部门不存在"}
    session.add.assert_not_called()
    session.flush.assert_not_called()


def test_department_with_staff_cannot_be_deleted(organization_api):
    client, session, _, _ = organization_api
    session.scalar.side_effect = [organization_api[2], 11]
    response = client.delete("/departments/7")
    assert response.status_code == 409
    assert "员工" in response.json()["detail"]
    session.delete.assert_not_called()


@pytest.mark.parametrize("resource", ["departments", "employees"])
@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_integrity_failure_is_safe_conflict(organization_api, resource, method):
    client, session, _, _ = organization_api
    session.flush.side_effect = IntegrityError("private SQL", {}, RuntimeError("private password"))
    body = {"name": "名称", **({"department_id": 7} if resource == "employees" else {})}
    response = client.request(method, f"/{resource}" if method == "POST" else f"/{resource}/7", **({"json": body} if method != "DELETE" else {}))
    assert response.status_code == 409
    assert "private" not in response.text
    assert session.begin.return_value.__exit__.call_args.args[0] is IntegrityError


@pytest.mark.parametrize("resource", ["departments", "employees"])
@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_commit_failure_never_reports_success(organization_api, resource, method):
    client, session, _, _ = organization_api
    session.begin.return_value.__exit__.side_effect = OperationalError("private SQL", {}, RuntimeError("private password"))
    body = {"name": "名称", **({"department_id": 7} if resource == "employees" else {})}
    response = client.request(method, f"/{resource}" if method == "POST" else f"/{resource}/7", **({"json": body} if method != "DELETE" else {}))
    assert response.status_code == 503
    assert response.json() == {"detail": "数据库暂不可用"}
    assert "private" not in response.text
