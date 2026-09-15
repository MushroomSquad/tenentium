from typing import Protocol

from src.shared_kernel.value_object import TenantContext, TenantRole
from src.team.domain.team_member import TeamMember


class ITeamPoliciesPort(Protocol):
    """Порт бизнес-правил доступа команды тенанта."""

    def can_view_team(self, tenant_context: TenantContext, org_slug: str) -> None:
        """Проверяет, что актор может видеть список команды тенанта org_slug. Иначе — TeamAccessDeniedError."""
        ...

    def can_manage_team(self, tenant_context: TenantContext, org_slug: str) -> None:
        """Проверяет, что актор может управлять командой тенанта org_slug (приглашать/менять роль/удалять). Иначе — TeamAccessDeniedError."""
        ...

    def can_change_role(
        self, members: list[TeamMember], member_id: str, new_role: TenantRole
    ) -> None:
        """Проверяет, что роль указанного участника можно сменить на new_role. Иначе — LastAdminError."""
        ...

    def can_remove_member(self, members: list[TeamMember], member_id: str) -> None:
        """Проверяет, что указанного участника можно убрать из команды. Иначе — LastAdminError."""
        ...
