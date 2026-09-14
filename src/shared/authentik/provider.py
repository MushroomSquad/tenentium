from collections.abc import AsyncIterable

import httpx
from dishka import Provider, Scope, provide

from src.shared.authentik.authentik_settings import AuthentikSettings, get_authentik_settings


class AuthentikProvider(Provider):
    scope = Scope.APP

    @provide
    def get_authentik_settings(self) -> AuthentikSettings:
        return get_authentik_settings()

    @provide(scope=Scope.REQUEST)
    async def get_http_client(
        self, settings: AuthentikSettings
    ) -> AsyncIterable[httpx.AsyncClient]:
        async with httpx.AsyncClient(base_url=settings.url) as client:
            yield client
