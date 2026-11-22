import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import MagicMock

from app.core.security import csrf_matches, csrf_token, hash_password, make_session_token, token_digest, verify_password
from app.db.dependencies import get_session
from app.main import create_app


@pytest.mark.parametrize("path", [
    "/auth/me", "/tasks", "/tasks/1", "/tasks/stats", "/departments", "/employees", "/accounts", "/audit-logs",
])
def test_anonymous_requests_are_rejected_before_database_access(path):
    with TestClient(create_app()) as client:
        assert client.get(path).status_code == 401
        assert client.app.state.database.engine is None


def test_password_hashes_use_independent_salts_and_validate():
    first = hash_password("correct local test password")
    second = hash_password("correct local test password")
    assert first != second
    assert first.startswith("$argon2id$")
    assert verify_password("correct local test password", first)
    assert not verify_password("wrong local test password", first)
    assert not verify_password("wrong local test password", "invalid")


def test_csrf_token_is_tied_to_a_single_session():
    token = make_session_token()
    other = make_session_token()
    assert token != token_digest(token)
    assert csrf_matches(token, csrf_token(token))
    assert not csrf_matches(other, csrf_token(token))
    assert not csrf_matches(token, "中文")
    assert token_digest("malformed") is None


def test_invalid_login_does_not_echo_input():
    app = create_app()
    app.dependency_overrides[get_session] = lambda: MagicMock(spec=Session)
    password = "private-test-value"
    with TestClient(app) as client:
        for payload in (
            {"username": "a", "password": password},
            {"username": "user", "password": {"bad": password}},
            {"username": "user", "password": password, "extra": password},
            {"invalid": {"password": password}},
        ):
            response = client.post("/auth/login", json=payload)
            assert response.status_code == 422
            assert password not in response.text
        assert client.post("/auth/login", json={"username": "user", "password": password},
                           headers={"Origin": "https://unknown.invalid"}).status_code == 403


def test_openapi_declares_session_scheme_on_protected_routes():
    schema = create_app().openapi()
    assert schema["components"]["securitySchemes"]["SessionCookie"] == {
        "type": "apiKey", "in": "cookie", "name": "eah_session",
    }
    assert schema["paths"]["/tasks/stats"]["get"]["security"] == [{"SessionCookie": []}]
    assert "security" not in schema["paths"]["/auth/login"]["post"]
    parameters = schema["paths"]["/tasks/{id}/assignee"]["patch"]["parameters"]
    assert {item["name"] for item in parameters} >= {"id", "X-CSRF-Token"}
