"""Низкоуровневые операции Authentik Admin API, нужные для провижининга тенантов."""

from src.shared.authentik.client import AuthentikAuthMode, BaseAuthentikClient


class AuthentikTenancyClient(BaseAuthentikClient):
    """
    Обёртка над Admin API `/core/groups/` для операций с группами тенанта.

    Ничего не знает про домен `tenancy` и про то, что означают конкретные группы —
    просто CRUD поверх Authentik-ресурса groups. Что создавать и что удалять —
    решает вызывающий (`AuthentikTenancyAdapter`).
    """

    async def get_or_create_group(self, name: str) -> None:
        response = await self._get(
            '/api/v3/core/groups/',
            auth=AuthentikAuthMode.SERVICE,
            params={'name': name},
        )
        if response.json()['results']:
            return
        await self._post(
            '/api/v3/core/groups/',
            auth=AuthentikAuthMode.SERVICE,
            json={'name': name, 'is_superuser': False},
        )

    async def find_group_pk(self, name: str) -> str | None:
        response = await self._get(
            '/api/v3/core/groups/',
            auth=AuthentikAuthMode.SERVICE,
            params={'name': name},
        )
        results = response.json()['results']
        return results[0]['pk'] if results else None

    async def delete_group(self, pk: str) -> None:
        """404 игнорируется — группа могла быть удалена ранее."""
        response = await self._request(
            'DELETE',
            f'/api/v3/core/groups/{pk}/',
            auth=AuthentikAuthMode.SERVICE,
        )
        if response.status_code == 404:
            return
        self._raise_for_status(response)
