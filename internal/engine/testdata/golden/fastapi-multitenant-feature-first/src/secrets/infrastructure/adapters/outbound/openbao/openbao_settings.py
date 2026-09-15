"""Настройки подключения к OpenBao (Vault-compatible API)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class OpenBaoSettings(BaseSettings):
    """
    Параметры подключения к OpenBao.

    `addr` соответствует переменной окружения `OPENBAO_ADDR`, `token` — `OPENBAO_TOKEN`.
    """

    model_config = SettingsConfigDict(env_prefix='OPENBAO_', extra='ignore')

    addr: str = 'http://localhost:8200'
    token: str = ''


@lru_cache
def get_openbao_settings() -> OpenBaoSettings:
    """Кэшированный экземпляр настроек. Для сброса — get_openbao_settings.cache_clear()."""
    return OpenBaoSettings()
