import json
from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.health import migration_head
from app.core.observability import logger
from app.db.dependencies import get_session
from app.main import create_app
from scripts.operations import http_report


@pytest.mark.parametrize("versions,expected", [
    ([migration_head()], 200), ([], 503), (["0002_identity"], 503),
    (OperationalError(None, None, Exception("private database details")), 503),
])
def test_readiness_requires_current_database(versions, expected):
    session = Mock()
    if isinstance(versions, Exception):
        session.scalars.side_effect = versions
    else:
        session.scalars.return_value.all.return_value = versions
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        session.scalars.assert_not_called()
        response = client.get("/ready")
        assert response.status_code == expected
        assert response.headers["cache-control"] == "no-store"
        assert "private database details" not in response.text
        contract = client.get("/openapi.json").json()["paths"]["/ready"]["get"]
        assert "X-Request-ID" in contract["responses"][str(expected)]["headers"]


def test_request_logs_correlate_errors_without_request_data(monkeypatch):
    log = Mock()
    monkeypatch.setattr(logger, "info", log)
    app = create_app()

    @app.get("/broken/{value}")
    def broken(value: str):
        raise ValueError("private exception message")

    with TestClient(app) as client:
        fail = client.get("/broken/private-path?q=secret", headers={"Cookie": "secret=private-cookie"})
        ok = client.get("/health")
        missing = client.get("/private-missing")
    assert [r.status_code for r in (fail, ok, missing)] == [500, 200, 404]
    assert fail.json() == {"detail": "服务内部错误"}
    lines = [call.args[0] for call in log.call_args_list]
    assert len(lines) == 3
    for response, line in zip((fail, ok, missing), lines, strict=True):
        record = json.loads(line)
        assert UUID(record["request_id"]).version == 4
        assert record["request_id"] == response.headers["X-Request-ID"]
        assert "private" not in line and "secret" not in line
    error = json.loads(lines[0])
    assert error["route"] == "/broken/{value}" and error["error"]["type"] == "ValueError"
    assert any(":broken:" in frame for frame in error["error"]["frames"])
    summary = http_report(["unrelated log", *lines])
    assert next(r for r in summary if r["route"] == "/broken/{value}")["server_error_rate"] == 1
    assert next(r for r in summary if r["route"] == "<unmatched>")["client_errors"] == 1


def test_api_prefix_preserves_private_headers_and_swagger_urls():
    with TestClient(create_app(), root_path="/api") as client:
        response = client.get("/api/tasks")
        assert response.status_code == 401
        assert response.headers["cache-control"] == "no-store"
        assert UUID(response.headers["X-Request-ID"]).version == 4
        assert "/api/openapi.json" in client.get("/api/docs").text
        assert {"url": "/api"} in client.get("/api/openapi.json").json()["servers"]
