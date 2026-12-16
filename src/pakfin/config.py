"""Environment-based PakFin configuration."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
import warnings

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"]


class Settings(BaseSettings):
    """Application settings loaded from ``PAKFIN_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="PAKFIN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        validate_default=True,
    )

    log_level: LogLevel = "INFO"

    data_dir: Path = Path("data")
    psx_data_path: Path = Path("data/psx_5year_data.csv")
    psx_backup_path: Path = Path("data/psx_5year_data_original_backup.csv")
    financial_documents_dir: Path = Path("financial_documents")
    vector_store_dir: Path = Path("chroma_documents")

    chat_model: str | None = None
    chat_model_provider: str | None = None
    embedding_model: str | None = None
    financial_data_provider: str | None = None

    llm_api_key: SecretStr | None = None
    # Compatibility with the conventional OpenAI variable name. The PakFin
    # prefixed setting remains canonical; conflicts produce a value-free warning.
    openai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="OPENAI_API_KEY",
        repr=False,
    )
    financial_data_api_key: SecretStr | None = None

    @model_validator(mode="after")
    def resolve_llm_api_key_alias(self) -> "Settings":
        pakfin_key = self.llm_api_key.get_secret_value() if self.llm_api_key else None
        openai_key = self.openai_api_key.get_secret_value() if self.openai_api_key else None
        if pakfin_key and openai_key and pakfin_key != openai_key:
            warnings.warn(
                "PAKFIN_LLM_API_KEY and OPENAI_API_KEY differ; "
                "PAKFIN_LLM_API_KEY takes precedence.",
                RuntimeWarning,
                stacklevel=2,
            )
        if not pakfin_key and openai_key:
            self.llm_api_key = self.openai_api_key
        return self

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.upper()
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached application settings instance."""

    return Settings()
