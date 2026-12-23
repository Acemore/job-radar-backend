from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = ""
    EXTERNAL_CORE_GATEWAY: str | None = None

    NETWORK_MAX_DIRECT_ATTEMPTS: int = 2
    NETWORK_BACKOFF_FACTOR: float = 0.5
    NETWORK_NODES_FILE: str = "nodes.txt"

    VACANCY_TTL_DAYS: int = 30

    DOCS_USERNAME: str | None = None
    DOCS_PASSWORD: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator(
        "DOCS_USERNAME", "DOCS_PASSWORD", "EXTERNAL_CORE_GATEWAY", mode="before"
    )
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


settings = Settings()
