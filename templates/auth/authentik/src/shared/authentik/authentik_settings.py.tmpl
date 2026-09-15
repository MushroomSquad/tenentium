"""Настройки подключения к Authentik — общие для идентификации (OIDC/ROPC) и Admin API."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthentikSettings(BaseSettings):
    """
    Параметры подключения к Authentik.

    Переменные окружения — с префиксом `AUTHENTIK_` (`AUTHENTIK_URL`,
    `AUTHENTIK_CLIENT_ID` и т.д.). `client_id`/`client_secret`/`flow_slug`
    нужны для OIDC/ROPC (`shared.auth`), `service_token` — для запросов к
    Admin API v3 (управление пользователями/группами/провайдерами;
    используется адаптерами bounded contexts, например `team`, `tenancy`).
    """

    model_config = SettingsConfigDict(env_prefix='AUTHENTIK_', extra='ignore')

    url: str = 'http://localhost:9000'
    client_id: str = 'platform'
    client_secret: str = ''
    flow_slug: str = 'default-authentication-flow'
    service_token: str = ''


@lru_cache
def get_authentik_settings() -> AuthentikSettings:
    """Кэшированный экземпляр настроек. Для сброса — get_authentik_settings.cache_clear()."""
    return AuthentikSettings()
