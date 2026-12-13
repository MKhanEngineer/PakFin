from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from pakfin.config import Settings


def settings_without_dotenv(**values: object) -> Settings:
    return Settings(_env_file=None, **values)


def test_defaults_are_safe_and_do_not_enable_external_providers() -> None:
    settings = settings_without_dotenv()

    assert settings.log_level == "INFO"
    assert settings.data_dir == Path("data")
    assert settings.psx_data_path == Path("data/psx_5year_data.csv")
    assert settings.psx_backup_path == Path("data/psx_5year_data_original_backup.csv")
    assert settings.financial_data_provider is None
    assert settings.llm_api_key is None
    assert settings.financial_data_api_key is None


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAKFIN_LOG_LEVEL", "debug")
    monkeypatch.setenv("PAKFIN_PSX_DATA_PATH", "tmp/prices.csv")
    monkeypatch.setenv("PAKFIN_FINANCIAL_DATA_PROVIDER", "sample-provider")
    monkeypatch.setenv("PAKFIN_FINANCIAL_DATA_API_KEY", "test-financial-secret")

    settings = Settings(_env_file=None)

    assert settings.log_level == "DEBUG"
    assert settings.psx_data_path == Path("tmp/prices.csv")
    assert settings.financial_data_provider == "sample-provider"
    assert isinstance(settings.financial_data_api_key, SecretStr)
    assert settings.financial_data_api_key.get_secret_value() == "test-financial-secret"


def test_dotenv_file_can_supply_local_settings(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("PAKFIN_LOG_LEVEL=WARNING\nPAKFIN_CHAT_MODEL=example-model\n")

    settings = Settings(_env_file=env_file)

    assert settings.log_level == "WARNING"
    assert settings.chat_model == "example-model"


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError):
        settings_without_dotenv(log_level="VERBOSE")


def test_secret_does_not_appear_in_settings_representation() -> None:
    secret = "test-secret-value"
    settings = settings_without_dotenv(llm_api_key=secret)

    assert secret not in repr(settings)
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == secret
