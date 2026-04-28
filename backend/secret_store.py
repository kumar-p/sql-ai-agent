from __future__ import annotations

import os
from typing import Any, Protocol

import structlog
from pydantic.fields import FieldInfo
from pydantic_settings import PydanticBaseSettingsSource

log = structlog.get_logger()


class SecretStore(Protocol):
    def get(self, key: str) -> str | None: ...


class EnvSecretStore:
    """Passes through — pydantic-settings env/dotenv sources handle all values."""

    def get(self, key: str) -> str | None:
        return None


class AzureKeyVaultSecretStore:
    """Reads secrets from Azure Key Vault using DefaultAzureCredential.

    In Azure App Service / AKS, DefaultAzureCredential picks up the managed
    identity automatically — no credentials in code or environment.

    Secret names are the field name lowercased with underscores replaced by
    dashes (e.g. ``database_url`` → ``database-url``).
    """

    def __init__(self, vault_url: str) -> None:
        from azure.identity import DefaultAzureCredential  # ty: ignore[unresolved-import]
        from azure.keyvault.secrets import SecretClient  # ty: ignore[unresolved-import]

        self._client = SecretClient(
            vault_url=vault_url, credential=DefaultAzureCredential()
        )

    def get(self, key: str) -> str | None:
        from azure.core.exceptions import ResourceNotFoundError  # ty: ignore[unresolved-import]

        try:
            return self._client.get_secret(key.replace("_", "-").lower()).value
        except ResourceNotFoundError:
            return None
        except Exception as exc:
            log.warning("key_vault_get_failed", key=key, error=str(exc))
            return None


def get_secret_store() -> SecretStore:
    """Factory: reads SECRET_STORE from env and returns the right implementation.

    SECRET_STORE=env   → EnvSecretStore (default, for local dev)
    SECRET_STORE=azure → AzureKeyVaultSecretStore (requires AZURE_KEY_VAULT_URL)
    """
    if os.environ.get("SECRET_STORE", "env").lower() == "azure":
        return AzureKeyVaultSecretStore(os.environ["AZURE_KEY_VAULT_URL"])
    return EnvSecretStore()


class SecretStoreSource(PydanticBaseSettingsSource):
    """pydantic-settings source backed by the configured SecretStore.

    Added at highest priority in settings_customise_sources. EnvSecretStore
    returns None for every key, so local .env behaviour is unchanged.
    AzureKeyVaultSecretStore overrides values read from environment variables.
    """

    def __init__(self, settings_cls: Any, store: SecretStore) -> None:
        super().__init__(settings_cls)
        self._store = store

    def get_field_value(
        self, field: FieldInfo, field_name: str
    ) -> tuple[Any, str, bool]:
        return self._store.get(field_name), field_name, False

    def __call__(self) -> dict[str, Any]:
        return {
            field_name: value
            for field_name, field_info in self.settings_cls.model_fields.items()
            if (value := self._store.get(field_name)) is not None
        }
