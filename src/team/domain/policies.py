from src.shared_kernel.policies import TenantRolePolicy
from src.shared_kernel.value_object import TenantContext, TenantRole
from src.team.domain.exceptions import LastAdminError, TeamAccessDeniedError
from src.team.domain.team_member import TeamMember


class TeamPolicies(TenantRolePolicy):
    """
    Бизнес-правила доступа команды тенанта.

    Отвечает за два разных класса решений:

    - "может ли актор вообще это делать" (`can_view_team`/`can_manage_team`) —
      проверка роли по identity-контексту вызывающего (`TenantContext`), решение
      принимается ДО обращения к данным команды. Наследуется от `TenantRolePolicy`
      (`shared_kernel`), чтобы не дублировать разбор `ctx.roles`/`ctx.grants` —
      здесь только решение, какая минимальная роль нужна для какого действия.

    - "не сломает ли это состояние команды" (`can_change_role`/`can_remove_member`) —
      инвариант "в команде должен остаться хотя бы один admin", проверяется по
      уже загруженному списку участников, не зависит от того, кто вызывает.

    Все проверочные методы возвращают `None` и молча пропускают, если действие
    разрешено, либо бросают исключение сами — вызывающий код (use case) не
    принимает решений о доступе, только зовёт нужный метод и продолжает работу.
    """

    def can_view_team(self, tenant_context: TenantContext, org_slug: str) -> None:
        """
        Проверяет, что актор может видеть список команды тенанта org_slug.

        Достаточно роли VIEWER и выше — либо по прямому членству в команде
        тенанта (`has_membership_role`), либо по разовому cross-tenant grant'у
        (`has_grant_role`, обычно у платформенного персонала). Раздача доступа
        на чтение сделана максимально широкой: просмотр команды не даёт
        возможности что-либо изменить, поэтому нет смысла ограничивать его
        сильнее, чем ограничен вообще любой доступ к тенанту.

        Raises:
            TeamAccessDeniedError: если у актора нет вообще никакой роли
                (ни по членству, ни по grant'у) в тенанте org_slug.
        """
        if self.has_membership_role(
            tenant_context, org_slug, TenantRole.VIEWER
        ) or self.has_grant_role(tenant_context, org_slug, TenantRole.VIEWER):
            return
        raise TeamAccessDeniedError

    def can_manage_team(self, tenant_context: TenantContext, org_slug: str) -> None:
        """
        Проверяет, что актор может управлять командой тенанта org_slug
        (приглашать участников, менять роли, удалять из команды).

        В отличие от `can_view_team`, требует роль не ниже ADMIN — управление
        составом команды — самое чувствительное действие в контексте (можно
        забрать доступ у других или назначить себе более широкие права), поэтому
        сознательно не даём его OPERATOR/VIEWER. Как и просмотр, доступ
        признаётся либо по прямому членству, либо по cross-tenant grant'у.

        Raises:
            TeamAccessDeniedError: если у актора нет роли ADMIN в тенанте
                org_slug ни по членству, ни по grant'у.
        """
        if self.has_membership_role(
            tenant_context, org_slug, TenantRole.ADMIN
        ) or self.has_grant_role(tenant_context, org_slug, TenantRole.ADMIN):
            return
        raise TeamAccessDeniedError

    def can_change_role(
        self, members: list[TeamMember], member_id: str, new_role: TenantRole
    ) -> None:
        """
        Проверяет, что роль участника member_id можно сменить на new_role, не
        оставив команду без единого admin.

        Ограничение срабатывает только в одном случае: участник СЕЙЧАС admin,
        и new_role — не admin (то есть его реально понижают). Если участника
        нет в переданном списке, если он не admin, или если новая роль тоже
        admin — менять роль всегда можно, инвариант не под угрозой.

        Note:
            Кто ИМЕЕТ ПРАВО инициировать смену роли — решает `can_manage_team`,
            вызываемый в use case раньше. Этот метод — про целостность данных
            команды, а не про права конкретного актора.

        Raises:
            LastAdminError: если member_id — единственный admin команды, а
                new_role понижает его до какой-либо другой роли.
        """
        member = next((m for m in members if m.id == member_id), None)
        if member is None or member.role != TenantRole.ADMIN or new_role == TenantRole.ADMIN:
            return
        if self._admin_count(members) <= 1:
            raise LastAdminError

    def can_remove_member(self, members: list[TeamMember], member_id: str) -> None:
        """
        Проверяет, что участника member_id можно убрать из команды, не оставив
        её без единого admin.

        Ограничение срабатывает только если member_id — admin. Если участника
        нет в переданном списке или он не admin — убрать можно всегда.

        Note:
            Как и в `can_change_role`, права самого актора на удаление
            (`can_manage_team`) проверяются в use case отдельно и раньше —
            здесь только защита инварианта "хотя бы один admin в команде".

        Raises:
            LastAdminError: если member_id — единственный admin команды.
        """
        member = next((m for m in members if m.id == member_id), None)
        if member is None or member.role != TenantRole.ADMIN:
            return
        if self._admin_count(members) <= 1:
            raise LastAdminError

    @staticmethod
    def _admin_count(members: list[TeamMember]) -> int:
        """Сколько среди members участников с ролью ADMIN."""
        return sum(1 for m in members if m.role == TenantRole.ADMIN)
