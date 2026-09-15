"""Базовый транспорт для Authentik REST API — общий для идентификации и Admin API."""

from enum import StrEnum
from typing import Protocol

import httpx

from src.shared.authentik.authentik_settings import AuthentikSettings
from src.shared.authentik.exceptions import AuthentikUnavailableError


class AuthentikCredentialsInjector(Protocol):
    """Знает, как встроить свой способ авторизации в kwargs HTTP-запроса."""

    def inject(self, kwargs: dict, settings: AuthentikSettings) -> dict: ...


class _ClientCredentialsInjector:
    """OAuth2 token endpoint: `client_id`/`client_secret` в form-encoded `data`."""

    def inject(self, kwargs: dict, settings: AuthentikSettings) -> dict:
        kwargs['data'] = {
            'client_id': settings.client_id,
            'client_secret': settings.client_secret,
            **(kwargs.get('data') or {}),
        }
        return kwargs


class _ServiceCredentialsInjector:
    """Admin REST API: Bearer `service_token` в заголовке."""

    def inject(self, kwargs: dict, settings: AuthentikSettings) -> dict:
        kwargs['headers'] = {
            'Authorization': f'Bearer {settings.service_token}',
            **(kwargs.get('headers') or {}),
        }
        return kwargs


class AuthentikAuthMode(StrEnum):
    """
    Способ авторизации запроса к Authentik — у него два независимых API с разной аутентификацией.

    CLIENT — OAuth2 token endpoint (`/application/o/token/`). Нужен
    `TokenClient` и ROPC (`get_token`).

    SERVICE — Admin REST API (`/api/v3/...`), не связан с OAuth2-клиентом
    вообще. Нужен Admin API адаптерам (например, `team`, `tenancy`).

    Каждый режим знает свой способ инъекции через `injector` — чтобы добавить
    новый режим авторизации, достаточно завести injector-класс и запись в
    `_INJECTORS`, не трогая `BaseAuthentikClient._request`.
    """

    CLIENT = 'client'
    SERVICE = 'service'

    @property
    def injector(self) -> AuthentikCredentialsInjector:
        return _INJECTORS[self]


_INJECTORS: dict[AuthentikAuthMode, AuthentikCredentialsInjector] = {
    AuthentikAuthMode.CLIENT: _ClientCredentialsInjector(),
    AuthentikAuthMode.SERVICE: _ServiceCredentialsInjector(),
}


class BaseAuthentikClient:
    """
    Базовый клиент Authentik REST API.

    Инкапсулирует транспорт (GET/POST/PATCH/DELETE поверх общего
    `httpx.AsyncClient`) и перевод сырых сбоёв HTTP-вызова в
    `AuthentikUnavailableError` — сетевые ошибки и таймауты (`_request`) и
    ответы с кодом ошибки (`_raise_for_status`). Наследники (`shared.auth.client.AuthClient`
    или Admin API адаптеры конкретных bounded contexts) получают эту защиту автоматически, просто
    вызывая `_get`/`_post`/`_patch`/`_delete`, и сами решают, что делать с
    самим ответом.

    Каждый вызов сам выбирает способ авторизации через `auth` (см.
    `AuthentikAuthMode`) — по умолчанию `None`, то есть без credentials
    (для JWKS/Flow Executor, которым они не нужны). Саму инъекцию делает
    injector конкретного режима — этот класс лишь зовёт его, не зная деталей.

    Метод `_request` (без проверки статуса) отдельно нужен там, где статус
    ответа — не признак сбоя транспорта, а часть бизнес-логики (например,
    `AuthClient.verify_user_password` сам решает, что делать с 400/401 от
    промежуточного шага flow — это часть логики самого flow, а не признак
    того, что Authentik недоступен).
    """

    def __init__(self, http_client: httpx.AsyncClient, settings: AuthentikSettings) -> None:
        self._http_client = http_client
        self._settings = settings

    async def _request(
        self,
        method: str,
        path: str,
        *,
        auth: AuthentikAuthMode | None = None,
        **kwargs,
    ) -> httpx.Response:
        """Отправляет запрос. Сетевые сбои — в `AuthentikUnavailableError`. Статус ответа не проверяет."""
        if auth is not None:
            kwargs = auth.injector.inject(kwargs, self._settings)

        try:
            return await self._http_client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise AuthentikUnavailableError(original_error=exc) from exc

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        """Поднимает `AuthentikUnavailableError`, если ответ пришёл с кодом ошибки."""
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise AuthentikUnavailableError(original_error=exc) from exc

    async def _get(
        self, path: str, *, auth: AuthentikAuthMode | None = None, **kwargs
    ) -> httpx.Response:
        response = await self._request('GET', path, auth=auth, **kwargs)
        self._raise_for_status(response)
        return response

    async def _post(
        self, path: str, *, auth: AuthentikAuthMode | None = None, **kwargs
    ) -> httpx.Response:
        response = await self._request('POST', path, auth=auth, **kwargs)
        self._raise_for_status(response)
        return response

    async def _patch(
        self, path: str, *, auth: AuthentikAuthMode | None = None, **kwargs
    ) -> httpx.Response:
        response = await self._request('PATCH', path, auth=auth, **kwargs)
        self._raise_for_status(response)
        return response

    async def _delete(
        self, path: str, *, auth: AuthentikAuthMode | None = None, **kwargs
    ) -> httpx.Response:
        response = await self._request('DELETE', path, auth=auth, **kwargs)
        self._raise_for_status(response)
        return response
