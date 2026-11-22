import os

import pytest

from app.db.testing import get_test_database_settings


@pytest.fixture(scope="session")
def test_database_settings():
    """仅真实 MySQL 测试申请此 fixture，普通测试不读取测试凭据。"""
    if os.environ.get("EAH_RUN_MYSQL_TESTS") != "1":
        pytest.skip("真实 MySQL 测试需显式启用")
    return get_test_database_settings()
