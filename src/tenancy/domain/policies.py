from src.shared_kernel.policies import PlatformRolePolicy
from src.shared_kernel.value_object import PlatformRole, TenantContext
from src.tenancy.domain.exceptions import (
    CannotDeletePlatformTenantError,
    TenancyAccessDeniedError,
)


class TenancyPolicies(PlatformRolePolicy):
    """
    Бизнес-правила доступа к управлению тенантами.

    Все операции над тенантами — платформенные, не тенантные: проверяется
    роль в спецтенанте `platform`, а не членство в конкретном тенанте клиента.
    Наследуется от `PlatformRolePolicy` (`shared_kernel`), чтобы не дублировать
    разбор `ctx.roles` с префиксом `platform:`.

    Все методы возвращают `None` при успехе или бросают исключение — use case
    не принимает решений о доступе, только вызывает нужный метод.
    """

    def can_view_tenants(self, tenant_context: TenantContext) -> None:
        """
        Проверяет, что актор может просматривать список тенантов и их данные.

        Достаточно роли platform:staff и выше — чтение не даёт возможности
        изменить состояние, поэтому открываем его всему платформенному персоналу.

        Raises:
            TenancyAccessDeniedError: если у актора нет платформенной роли
                не ниже STAFF.
        """
        if self.has_role(tenant_context, PlatformRole.STAFF):
            return
        raise TenancyAccessDeniedError

    def can_manage_tenants(self, tenant_context: TenantContext) -> None:
        """
        Проверяет, что актор может создавать, обновлять тенанты.

        Требует platform:admin — изменение тенантов затрагивает внешние системы
        (Authentik, OpenBao, Temporal), поэтому недостаточно роли staff.

        Raises:
            TenancyAccessDeniedError: если у актора нет роли platform:admin.
        """
        if self.has_role(tenant_context, PlatformRole.ADMIN):
            return
        raise TenancyAccessDeniedError

    def can_delete_tenant(self, tenant_context: TenantContext, org_slug: str) -> None:
        """
        Проверяет права на удаление тенанта и защищает зарезервированный платформенный тенант.

        Сначала проверяет роль (platform:admin), затем — что цель не `platform`.
        Порядок намеренный: нет смысла говорить об ограничении slug'а актору
        без достаточной роли.

        Raises:
            TenancyAccessDeniedError: если у актора нет роли platform:admin.
            CannotDeletePlatformTenantError: если org_slug == 'platform'.
        """
        if not self.has_role(tenant_context, PlatformRole.ADMIN):
            raise TenancyAccessDeniedError
        if org_slug == 'platform':
            raise CannotDeletePlatformTenantError
