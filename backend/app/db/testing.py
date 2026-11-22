"""测试连接必须使用独立配置和独立账号，不提供开发库回退路径。"""
from pydantic import ValidationError
from sqlalchemy import text

from app.core.config import DatabaseSettings, TestDatabaseSettings
from app.db.session import create_database_engine


class TestDatabaseSafetyError(ValueError):
    __test__ = False


def validate_test_settings(settings: TestDatabaseSettings) -> None:
    if not settings.name.casefold().endswith("_test"):
        raise TestDatabaseSafetyError("测试库名必须以 _test 结尾，禁止使用 _dev 或系统库。")
    try:
        development = DatabaseSettings()
    except ValidationError:
        development = None
    if development is not None:
        if settings.name.casefold() == development.name.casefold():
            raise TestDatabaseSafetyError("测试库不能与开发库同名。")
        if settings.user.casefold() == development.user.casefold():
            raise TestDatabaseSafetyError("测试必须使用独立账号，不能复用开发账号。")


def get_test_database_settings() -> TestDatabaseSettings:
    try:
        settings = TestDatabaseSettings()
    except ValidationError as error:
        fields = sorted({"TEST_DB_" + str(item["loc"][0]).upper() for item in error.errors(include_input=False)})
        raise TestDatabaseSafetyError("测试配置无效，请在本地填写：" + ", ".join(fields)) from None
    validate_test_settings(settings)
    return settings


def create_test_database_engine(settings=None):
    settings = settings or get_test_database_settings()
    validate_test_settings(settings)
    engine = create_database_engine(settings)
    try:
        with engine.connect() as connection:
            actual = connection.execute(text("SELECT DATABASE()")).scalar_one()
            if actual is None or actual.casefold() != settings.name.casefold() or not actual.casefold().endswith("_test"):
                raise TestDatabaseSafetyError("实际连接目标不符合测试库配置，已拒绝测试。")
        return engine
    except BaseException:
        engine.dispose()
        raise
