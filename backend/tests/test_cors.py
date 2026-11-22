from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings


DEVELOPMENT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


@pytest.fixture(autouse=True)
def isolate_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """隔离真实 .env 和外部环境变量，让跨域测试结果可重复。"""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("APP_NAME", "Enterprise AI Hub CORS Test")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)


@pytest.fixture
def client() -> Iterator[TestClient]:
    # main 导入时会创建应用，先隔离配置再导入，避免读取真实 .env。
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.mark.parametrize("origin", DEVELOPMENT_ORIGINS)
def test_health_allows_development_origins(
    client: TestClient, origin: str
) -> None:
    response = client.get("/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"


def test_unknown_origin_cannot_read_cross_origin_response(
    client: TestClient,
) -> None:
    """CORS 由浏览器执行；未知来源仍可收到 HTTP 响应，不等于认证拦截。"""
    response = client.get(
        "/health", headers={"Origin": "https://unknown.example.test"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("origin", DEVELOPMENT_ORIGINS)
def test_preflight_allows_get_from_development_origins(
    client: TestClient, origin: str
) -> None:
    response = client.options(
        "/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-methods"] == "GET, POST, PUT, PATCH, DELETE"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_preflight_rejects_unknown_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "https://unknown.example.test",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_preflight_rejects_unconfigured_method(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": DEVELOPMENT_ORIGINS[0],
            "Access-Control-Request-Method": "TRACE",
        },
    )

    assert response.status_code == 400
    assert response.headers["access-control-allow-methods"] == "GET, POST, PUT, PATCH, DELETE"


def test_environment_variable_replaces_default_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """自定义来源替换默认值，避免无意保留额外的开发来源。"""
    from app.main import create_app

    custom_origin = "https://portal.example.test"
    monkeypatch.setenv("CORS_ORIGINS", '["https://portal.example.test"]')

    with TestClient(create_app()) as test_client:
        response = test_client.get("/health", headers={"Origin": custom_origin})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == custom_origin

        for origin in DEVELOPMENT_ORIGINS:
            response = test_client.get("/health", headers={"Origin": origin})
            assert response.status_code == 200
            assert "access-control-allow-origin" not in response.headers
