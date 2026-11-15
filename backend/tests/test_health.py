from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok() -> None:
    """验证对外约定的状态码、响应类型和 JSON 内容。"""
    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {
        "status": "ok",
        "service": "enterprise-ai-hub",
    }


def test_app_title_uses_environment_variable(monkeypatch) -> None:
    """验证环境变量会影响实际创建的应用。"""
    monkeypatch.setenv("APP_NAME", "Enterprise AI Hub Test")

    with TestClient(create_app()) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Enterprise AI Hub Test"
