from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    model_dir: Path
    persistence: Literal["sql", "disabled"]
    database_url: str | None = None
    api_key: SecretStr

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value):
        if not value.get_secret_value().strip():
            raise ValueError("API_KEY nie może być pusty")
        return value
