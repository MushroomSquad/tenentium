from typing import Protocol

from src.shared_kernel.value_object import TenantContext


class ITenancyPoliciesPort(Protocol):
    """Порт бизнес-правил доступа к управлению тенантами."""

    def can_view_tenants(self, tenant_context: TenantContext) -> None:
        """Проверяет, что актор может просматривать тенанты (минимум platform:staff). Иначе — TenancyAccessDeniedError."""
        ...

    def can_manage_tenants(self, tenant_context: TenantContext) -> None:
        """Проверяет, что актор может управлять тенантами (минимум platform:admin). Иначе — TenancyAccessDeniedError."""
        ...

    def can_delete_tenant(self, tenant_context: TenantContext, org_slug: str) -> None:
        """Проверяет права на удаление и что org_slug != 'platform'. Иначе — TenancyAccessDeniedError / CannotDeletePlatformTenantError."""
        ...
