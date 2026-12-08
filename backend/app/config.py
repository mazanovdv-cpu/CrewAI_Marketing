"""Настройки ProxyAPI. Значения секретов читаются только из окружения."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    proxyapi_key: str = ""
    proxyapi_base_url: str = ""
    model_name: str = ""

    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def missing(self) -> list[str]:
        names: list[str] = []
        if not self.proxyapi_base_url.strip():
            names.append("PROXYAPI_BASE_URL")
        if not self.model_name.strip():
            names.append("MODEL_NAME")
        return names


settings = Settings()
