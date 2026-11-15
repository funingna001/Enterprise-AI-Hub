from app.core.config import Settings


def test_environment_variables_override_dotenv(tmp_path, monkeypatch) -> None:
    """在临时目录验证配置优先级，不修改项目的真实 .env。"""
    env_file = tmp_path / ".env"
    env_file.write_text(
        'APP_NAME="Name From File"\nAPP_ENV=test\n', encoding="utf-8"
    )
    monkeypatch.setenv("APP_NAME", "Name From Environment")
    monkeypatch.delenv("APP_ENV", raising=False)

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "Name From Environment"
    assert settings.app_env == "test"
