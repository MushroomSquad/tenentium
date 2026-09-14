"""Низкоуровневые операции Authentik Admin API над пользователями и группами."""

from src.shared.authentik.client import AuthentikAuthMode, BaseAuthentikClient
from src.team.infrastructure.adapters.outbound.authentik.authentik_models import (
    AuthentikGroupDetailModel,
    AuthentikGroupModel,
    AuthentikUserModel,
)


class AuthentikUsersGroupsClient(BaseAuthentikClient):
    """
    Обёртка над Admin API `/core/users/` и `/core/groups/`.

    Ничего не знает про роли команды тенанта или домен `team` — просто CRUD
    поверх Authentik-ресурсов users/groups. Что означают конкретные группы —
    решает вызывающий (например, `AuthentikTeamRepository`).
    """

    async def find_group(self, name: str) -> AuthentikGroupModel | None:
        response = await self._get(
            '/api/v3/core/groups/',
            auth=AuthentikAuthMode.SERVICE,
            params={'name': name},
        )
        results = response.json()['results']
        return AuthentikGroupModel.model_validate(results[0]) if results else None

    async def get_or_create_group(self, name: str) -> AuthentikGroupModel:
        group = await self.find_group(name)
        if group is not None:
            return group
        response = await self._post(
            '/api/v3/core/groups/',
            auth=AuthentikAuthMode.SERVICE,
            json={'name': name, 'is_superuser': False},
        )
        return AuthentikGroupModel.model_validate(response.json())

    async def list_group_members(self, group_pk: str) -> list[AuthentikUserModel]:
        response = await self._get(
            f'/api/v3/core/groups/{group_pk}/',
            auth=AuthentikAuthMode.SERVICE,
        )
        return AuthentikGroupDetailModel.model_validate(response.json()).users_obj

    async def add_user_to_group(self, group_pk: str, user_pk: int) -> None:
        await self._post(
            f'/api/v3/core/groups/{group_pk}/add_user/',
            auth=AuthentikAuthMode.SERVICE,
            json={'pk': user_pk},
        )

    async def remove_user_from_group(self, group_pk: str, user_pk: int) -> None:
        await self._post(
            f'/api/v3/core/groups/{group_pk}/remove_user/',
            auth=AuthentikAuthMode.SERVICE,
            json={'pk': user_pk},
        )

    async def get_user(self, user_pk: int) -> AuthentikUserModel | None:
        """Прямой lookup пользователя по id. 404 — валидный ответ "не найден", а не сбой транспорта."""
        response = await self._request(
            'GET', f'/api/v3/core/users/{user_pk}/', auth=AuthentikAuthMode.SERVICE
        )
        if response.status_code == 404:
            return None
        self._raise_for_status(response)
        return AuthentikUserModel.model_validate(response.json())

    async def get_user_by_username(self, username: str) -> AuthentikUserModel | None:
        response = await self._get(
            '/api/v3/core/users/',
            auth=AuthentikAuthMode.SERVICE,
            params={'username': username},
        )
        results = response.json()['results']
        return AuthentikUserModel.model_validate(results[0]) if results else None

    async def create_user(self, username: str, email: str, name: str) -> AuthentikUserModel:
        response = await self._post(
            '/api/v3/core/users/',
            auth=AuthentikAuthMode.SERVICE,
            json={
                'username': username,
                'email': email,
                'name': name or username,
                'is_active': True,
                'path': 'users',
                'type': 'internal',
            },
        )
        return AuthentikUserModel.model_validate(response.json())
