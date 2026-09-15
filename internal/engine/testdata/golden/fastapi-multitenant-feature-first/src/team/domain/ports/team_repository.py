from typing import Protocol

from src.shared_kernel.value_object import TenantRole
from src.team.domain.team_member import TeamMember


class ITeamRepositoryPort(Protocol):
    """Порт хранилища участников команды тенанта."""

    async def list_members(self, org_slug: str) -> list[TeamMember]:
        """Список участников команды тенанта."""
        ...

    async def get_member(self, org_slug: str, member_id: str) -> TeamMember | None:
        """Участник команды тенанта по id. Возвращает None, если не найден."""
        ...

    async def add_member(self, org_slug: str, member: TeamMember) -> TeamMember:
        """Добавляет участника в команду тенанта и возвращает сохранённого участника с присвоенным id."""
        ...

    async def update_member_role(self, org_slug: str, member_id: str, role: TenantRole) -> None:
        """Меняет роль участника команды тенанта."""
        ...

    async def remove_member(self, org_slug: str, member_id: str) -> None:
        """Убирает участника из команды тенанта."""
        ...
