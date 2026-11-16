import os
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymysql.err import OperationalError as MySQLOperationalError
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from app.core.config import DatabaseSettings, Settings
from app.db import session as db_session
from scripts import db as db_cli


# 仅用于测试的假凭据，不读取开发者的真实数据库配置。
TEST_PASSWORD = "test-only:p@ss/#?&=%中文"
TEST_VALUES = {
    "name": "unit_test_database_7",
    "user": "unit_test_user_7",
    "password": TEST_PASSWORD,
}


@pytest.fixture(autouse=True)
def isolate_database_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """关闭真实 .env，并清除所有外部 DB_ 变量，禁止误连真实数据库。"""
    monkeypatch.setitem(DatabaseSettings.model_config, "env_file", None)
    for name in tuple(os.environ):
        if name.upper().startswith("DB_"):
            monkeypatch.delenv(name, raising=False)


@pytest.fixture
def configured_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in TEST_VALUES.items():
        monkeypatch.setenv(f"DB_{name.upper()}", value)


def test_environment_overrides_utf8_dotenv_and_password_is_hidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        'DB_NAME="database_from_file"\n'
        'DB_USER="user_from_file"\n'
        f"DB_PASSWORD='{TEST_PASSWORD}'\n"
        'APP_NAME="Ignored Application Setting"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("DB_NAME", "database_from_environment")

    settings = DatabaseSettings(_env_file=env_file)

    assert settings.name == "database_from_environment"
    assert settings.user == "user_from_file"
    assert settings.host == "127.0.0.1"
    assert settings.port == 3306
    assert settings.password.get_secret_value() == TEST_PASSWORD
    assert TEST_PASSWORD not in repr(settings)
    assert TEST_PASSWORD not in settings.model_dump_json()


def test_missing_database_credentials_are_rejected() -> None:
    with pytest.raises(ValidationError) as captured:
        DatabaseSettings()

    fields = {error["loc"][0] for error in captured.value.errors()}
    assert fields == {"name", "user", "password"}


def test_empty_database_credentials_are_rejected() -> None:
    with pytest.raises(ValidationError) as captured:
        DatabaseSettings(name="", user="", password="")

    fields = {error["loc"][0] for error in captured.value.errors()}
    assert fields == {"name", "user", "password"}


@pytest.mark.parametrize("port", [0, 65536, "private-invalid-port-value"])
def test_invalid_port_is_rejected_without_echoing_input(port: int | str) -> None:
    with pytest.raises(ValidationError) as captured:
        DatabaseSettings(port=port, **TEST_VALUES)

    assert captured.value.errors()[0]["loc"] == ("port",)
    assert "private-invalid-port-value" not in str(captured.value)
    assert TEST_PASSWORD not in str(captured.value)


def test_engine_uses_safe_url_and_connection_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = MagicMock(spec=Engine)
    build_engine = Mock(return_value=engine)
    monkeypatch.setattr(db_session, "create_engine", build_engine)

    result = db_session.create_database_engine(DatabaseSettings(**TEST_VALUES))

    assert result is engine
    build_engine.assert_called_once()
    url = build_engine.call_args.args[0]
    options = build_engine.call_args.kwargs
    assert url.drivername == "mysql+pymysql"
    assert url.username == TEST_VALUES["user"]
    assert url.password == TEST_PASSWORD
    assert url.query["charset"] == "utf8mb4"
    assert TEST_PASSWORD not in repr(url)
    assert "***" in repr(url)
    assert options["pool_pre_ping"] is True
    assert options["echo"] is False
    assert options["hide_parameters"] is True
    connection_options = options["connect_args"]
    assert connection_options["connect_timeout"] == 5
    assert connection_options["read_timeout"] == 5
    assert connection_options["write_timeout"] == 5
    assert (
        connection_options["init_command"].replace(" ", "").casefold()
        == "settime_zone='+00:00'"
    )
    engine.connect.assert_not_called()


def test_engine_and_session_creation_do_not_connect_or_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """使用真实 SQLAlchemy 对象，但将连接入口替换为禁止连接的 mock。"""
    connect = Mock(side_effect=AssertionError("测试期间禁止连接 MySQL"))
    monkeypatch.setattr(Engine, "connect", connect)
    engine = db_session.create_database_engine(DatabaseSettings(**TEST_VALUES))

    try:
        assert TEST_PASSWORD not in repr(engine)
        factory = db_session.create_session_factory(engine)
        with factory() as session:
            commit = Mock()
            monkeypatch.setattr(session, "commit", commit)
            assert session.expire_on_commit is False
            session.begin()
        commit.assert_not_called()
        connect.assert_not_called()
    finally:
        engine.dispose()


def test_health_works_without_database_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("APP_NAME", "Enterprise AI Hub Test")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("CORS_ORIGINS", "[]")
    build_engine = Mock(side_effect=AssertionError("健康接口不应创建数据库引擎"))
    monkeypatch.setattr(db_session, "create_database_engine", build_engine)
    from app.main import create_app

    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    build_engine.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    [("DB_NAME", None), ("DB_PORT", "private-invalid-port-value")],
)
def test_cli_invalid_configuration_does_not_connect_or_echo_values(
    field: str,
    value: str | None,
    configured_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if value is None:
        monkeypatch.delenv(field)
    else:
        monkeypatch.setenv(field, value)
    build_engine = Mock()
    monkeypatch.setattr(db_cli, "create_database_engine", build_engine)

    assert db_cli.main(["check"]) == 2

    build_engine.assert_not_called()
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert field in output
    for private_value in [*TEST_VALUES.values(), "private-invalid-port-value"]:
        assert private_value not in output


def test_cli_connection_failure_hides_driver_details_and_disposes_engine(
    configured_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    engine = MagicMock(spec=Engine)
    engine.connect.side_effect = OperationalError(
        "SELECT 1",
        {"password": TEST_PASSWORD},
        RuntimeError(f"private-driver-detail: {TEST_PASSWORD}"),
    )
    monkeypatch.setattr(db_cli, "create_database_engine", Mock(return_value=engine))

    assert db_cli.main(["check"]) == 1

    engine.dispose.assert_called_once()
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert TEST_PASSWORD not in output
    assert "private-driver-detail" not in output
    assert "OperationalError" not in output


@pytest.mark.parametrize(
    ("error_code", "reason"),
    [(1045, "账号认证失败"), (1049, "目标库不存在")],
)
def test_cli_known_mysql_errors_show_safe_reason_and_dispose_engine(
    error_code: int,
    reason: str,
    configured_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """模拟真实驱动错误码，保留诊断信息但不泄露原始错误详情。"""
    engine = MagicMock(spec=Engine)
    engine.connect.side_effect = OperationalError(
        "SELECT 1",
        {"password": TEST_PASSWORD},
        MySQLOperationalError(error_code, f"private-driver-detail: {TEST_PASSWORD}"),
    )
    monkeypatch.setattr(db_cli, "create_database_engine", Mock(return_value=engine))

    assert db_cli.main(["check"]) == 1

    engine.dispose.assert_called_once()
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert str(error_code) in output
    assert reason in output
    assert TEST_PASSWORD not in output
    assert "private-driver-detail" not in output
    assert "OperationalError" not in output


@pytest.mark.parametrize(("query_result", "exit_code"), [(1, 0), (0, 1)])
def test_cli_checks_select_result_and_closes_resources(
    query_result: int,
    exit_code: int,
    configured_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    engine = MagicMock(spec=Engine)
    connection_context = engine.connect.return_value
    connection = connection_context.__enter__.return_value
    connection.execute.return_value.scalar_one.return_value = query_result
    monkeypatch.setattr(db_cli, "create_database_engine", Mock(return_value=engine))

    assert db_cli.main(["check"]) == exit_code

    engine.connect.assert_called_once()
    connection.execute.assert_called_once()
    statement = connection.execute.call_args.args[0]
    assert " ".join(str(statement).strip().rstrip(";").split()).upper() == "SELECT 1"
    connection_context.__exit__.assert_called_once()
    engine.dispose.assert_called_once()
    captured = capsys.readouterr()
    assert TEST_PASSWORD not in captured.out + captured.err
