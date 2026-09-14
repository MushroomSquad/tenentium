"""Настройки подключения к Temporal (опциональный неймспейс-хук провижининга тенантов)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class TemporalSettings(BaseSettings):
    """
    Параметры подключения к Temporal.

    Переменные окружения — с префиксом `TEMPORAL_`. `enabled=False` отключает
    провижининг Temporal namespace для тенантов целиком (см.
    `tenancy.infrastructure.adapters.outbound.temporal.temporal_tenancy_adapter`
    и `NullTemporalTenancyAdapter`) — полезно для окружений, где Temporal не
    поднят вовсе.
    """

    model_config = SettingsConfigDict(env_prefix='TEMPORAL_', extra='ignore')

    enabled: bool = False
    host: str = 'localhost:7233'
    namespace: str = 'default'


@lru_cache
def get_temporal_settings() -> TemporalSettings:
    """Кэшированный экземпляр настроек. Для сброса — get_temporal_settings.cache_clear()."""
    return TemporalSettings()
