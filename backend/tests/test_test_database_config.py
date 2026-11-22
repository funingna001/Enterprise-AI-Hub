from unittest.mock import MagicMock

import pytest
from sqlalchemy import Engine

from app.core.config import DatabaseSettings, TestDatabaseSettings
from app.db import testing
from app.db.testing import TestDatabaseSafetyError


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setitem(TestDatabaseSettings.model_config, "env_file", None)
    monkeypatch.setitem(DatabaseSettings.model_config, "env_file", None)
    import os
    for name in tuple(os.environ):
        if name.startswith(("TEST_DB_", "DB_")):
            monkeypatch.delenv(name)


def settings(**values):
    return TestDatabaseSettings(name="isolated_test", user="test_only", password="unit-secret", **values)


def test_missing_test_configuration_never_falls_back_to_development(monkeypatch):
    for key, value in {"NAME": "company_dev", "USER": "developer", "PASSWORD": "private-password"}.items():
        monkeypatch.setenv("DB_" + key, value)
    with pytest.raises(TestDatabaseSafetyError) as error:
        testing.get_test_database_settings()
    assert "TEST_DB_" in str(error.value)
    assert "private-password" not in str(error.value)


@pytest.mark.parametrize("name", ["company_dev", "mysql", "sys", "information_schema", "company", "company_test_backup"])
def test_non_test_names_rejected(name):
    value = TestDatabaseSettings(name=name, user="isolated", password="unit-secret")
    with pytest.raises(TestDatabaseSafetyError):
        testing.validate_test_settings(value)


@pytest.mark.parametrize("field,value", [("NAME", "ISOLATED_TEST"), ("USER", "TEST_ONLY")])
def test_development_schema_or_account_cannot_be_reused(monkeypatch, field, value):
    for key, entry in {"NAME": "company_dev", "USER": "developer", "PASSWORD": "private"}.items():
        monkeypatch.setenv("DB_" + key, entry)
    monkeypatch.setenv("DB_" + field, value)
    with pytest.raises(TestDatabaseSafetyError):
        testing.validate_test_settings(settings())


def test_independent_prefix_and_hidden_secret(monkeypatch):
    for key, value in {"NAME": "isolated_test", "USER": "test_only", "PASSWORD": "private-unit-password"}.items():
        monkeypatch.setenv("TEST_DB_" + key, value)
    result = testing.get_test_database_settings()
    assert result.name == "isolated_test"
    assert "private-unit-password" not in repr(result)
    assert "private-unit-password" not in result.model_dump_json()


def test_actual_schema_is_checked_before_fixture_use(monkeypatch):
    engine = MagicMock(spec=Engine)
    engine.connect.return_value.__enter__.return_value.execute.return_value.scalar_one.return_value = "company_dev"
    monkeypatch.setattr(testing, "create_database_engine", lambda value: engine)
    with pytest.raises(TestDatabaseSafetyError):
        testing.create_test_database_engine(settings())
    engine.dispose.assert_called_once()
