from typing import Protocol

from src.shared_kernel.value_object import TenantContext


class ISecretsPoliciesPort(Protocol):
    """Порт бизнес-правил доступа к секретам тенанта."""

    def can_view_secrets(self, tenant_context: TenantContext, org_slug: str) -> None:
        """Проверяет, что актор может читать секреты тенанта org_slug. Иначе — SecretsAccessDeniedError."""
        ...

    def can_manage_secrets(self, tenant_context: TenantContext, org_slug: str) -> None:
        """Проверяет, что актор может изменять секреты тенанта org_slug (записывать/удалять). Иначе — SecretsAccessDeniedError."""
        ...
