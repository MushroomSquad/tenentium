from src.shared.authentik.exceptions import AuthentikUnavailableError
from src.shared_kernel.value_object import TenantRole
from src.team.domain.team_member import TeamMember
from src.team.infrastructure.adapters.outbound.authentik.authentik_models import (
    AuthentikGroupModel,
    AuthentikUserModel,
)
from src.team.infrastructure.adapters.outbound.authentik.authentik_users_groups_client import (
    AuthentikUsersGroupsClient,
)


class AuthentikTeamRepository:
    """
    Реализация `ITeamRepositoryPort` поверх Authentik Admin API.

    Роль участника кодируется членством в группе `{org_slug}:{role}` — та же
    схема, что использует `TenantRolePolicy` для разбора claims из JWT. Своей
    таблицы участников у нас нет: Authentik — единственный источник истины.

    Сам по HTTP не ходит — делегирует `AuthentikUsersGroupsClient`, а сам
    знает только, что означают конкретные группы/роли в терминах команды
    тенанта (в отличие от клиента, который ничего не знает про `team`).
    """

    def __init__(self, users_groups_client: AuthentikUsersGroupsClient) -> None:
        self._client = users_groups_client

    async def list_members(self, org_slug: str) -> list[TeamMember]:
        """Собирает участников из групп `{org_slug}:{role}` по каждой роли, дедуплицируя по id."""
        members: dict[str, TeamMember] = {}
        role_groups = await self._existing_role_groups(org_slug)
        for role, group in role_groups:
            for user in await self._client.list_group_members(group.pk):
                members[str(user.pk)] = user.to_entity(role)
        return list(members.values())

    async def get_member(self, org_slug: str, member_id: str) -> TeamMember | None:
        """Прямой lookup пользователя по id; роль определяется по имени его групп `{org_slug}:{role}`."""
        user = await self._client.get_user(int(member_id))
        if user is None:
            return None

        role = self._extract_role(user, org_slug)
        if role is None:
            return None

        return user.to_entity(role)

    async def add_member(self, org_slug: str, member: TeamMember) -> TeamMember:
        """Находит или создаёт пользователя Authentik и добавляет его в группу нужной роли."""
        user = await self._client.get_user_by_username(member.username)
        if user is None:
            user = await self._client.create_user(member.username, member.email, member.name)

        group = await self._client.get_or_create_group(f'{org_slug}:{member.role}')
        await self._client.add_user_to_group(group.pk, user.pk)

        return user.to_entity(member.role)

    async def update_member_role(self, org_slug: str, member_id: str, role: TenantRole) -> None:
        """Убирает участника из всех ролевых групп тенанта и добавляет в группу новой роли."""
        user_pk = int(member_id)
        await self._remove_from_all_role_groups(org_slug, user_pk)

        group = await self._client.get_or_create_group(f'{org_slug}:{role}')
        await self._client.add_user_to_group(group.pk, user_pk)

    async def remove_member(self, org_slug: str, member_id: str) -> None:
        """Убирает участника из всех ролевых групп тенанта (полноценно не удаляет пользователя из Authentik)."""
        await self._remove_from_all_role_groups(org_slug, int(member_id))

    async def _remove_from_all_role_groups(self, org_slug: str, user_pk: int) -> None:
        role_groups = await self._existing_role_groups(org_slug)
        for _, group in role_groups:
            try:
                await self._client.remove_user_from_group(group.pk, user_pk)
            except AuthentikUnavailableError:
                # Участник мог не состоять в этой конкретной ролевой группе —
                # не повод останавливать чистку остальных групп.
                pass

    async def _existing_role_groups(
        self, org_slug: str
    ) -> list[tuple[TenantRole, AuthentikGroupModel]]:
        """Пары (роль, группа) по всем ролям тенанта — только те, что реально существуют в Authentik."""
        pairs = []
        for role in TenantRole.all():
            group = await self._client.find_group(f'{org_slug}:{role}')
            if group is not None:
                pairs.append((role, group))
        return pairs

    @staticmethod
    def _extract_role(user: AuthentikUserModel, org_slug: str) -> TenantRole | None:
        """Ищет среди групп пользователя запись `{org_slug}:{role}` — та же схема, что и в claims JWT."""
        prefix = f'{org_slug}:'
        for group in user.groups_obj:
            if group.name.startswith(prefix):
                value = group.name[len(prefix):]
                if value in TenantRole:
                    return TenantRole(value)
        return None
