"""
Self-contained DI-провайдер клиента Temporal.

В отличие от эталонной реализации (`tenancy.infrastructure.provider` в
platform-backend), где `get_temporal_client` мид-миграционно импортировал
несуществующий в этом шаблоне `app.temporal.client`, здесь клиент строится
напрямую из `TemporalSettings` — никакой зависимости на внешний модуль.

`Client.connect` вызывается лениво и только один раз за время жизни
приложения (`Scope.APP`), т.к. установление соединения — недешёвая операция.
"""

from dishka import Provider, Scope, provide
from temporalio.client import Client

from src.shared.temporal.temporal_settings import TemporalSettings, get_temporal_settings


class TemporalProvider(Provider):
    scope = Scope.APP

    @provide
    def get_temporal_settings(self) -> TemporalSettings:
        return get_temporal_settings()

    @provide
    async def get_temporal_client(self, settings: TemporalSettings) -> Client:
        return await Client.connect(settings.host, namespace=settings.namespace)
