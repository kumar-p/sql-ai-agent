from typing import Literal

from pydantic import AnyHttpUrl, PostgresDsn
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: PostgresDsn
    db_query_timeout_seconds: int = 30

    # LLM — any OpenAI-compatible endpoint (used by the SQL agent)
    llm_api_key: str
    llm_model: str = "gpt-4o"
    llm_base_url: AnyHttpUrl | None = None

    # Eval LLM — judge model used by DeepEval (falls back to agent LLM if unset)
    eval_llm_api_key: str | None = None
    eval_llm_model: str | None = None
    eval_llm_base_url: AnyHttpUrl | None = None

    # API authentication (None = disabled; never disable in production)
    api_key: str | None = None

    # Rate limiting
    rate_limit_query: str = "10/minute"
    rate_limit_schema: str = "60/minute"

    # Agent behaviour
    agent_max_retries: int = 1

    # OpenTelemetry — exporter is swappable via OTEL_EXPORTER env var
    otel_exporter: Literal["console", "azure"] = "console"
    otel_service_name: str = "sql-data-agent"
    applicationinsights_connection_string: str | None = None
    # Secret store — backend is swappable via SECRET_STORE env var
    secret_store: Literal["env", "azure"] = "env"
    azure_key_vault_url: str | None = None

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        from secret_store import SecretStoreSource, get_secret_store

        return (
            init_settings,
            SecretStoreSource(settings_cls, get_secret_store()),
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )


settings = Settings()  # ty: ignore[missing-argument]
