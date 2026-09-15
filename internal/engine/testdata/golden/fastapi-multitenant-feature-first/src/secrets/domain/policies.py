from src.shared_kernel.policies import TenantRolePolicy
from src.shared_kernel.value_object import TenantContext, TenantRole
from src.secrets.domain.exceptions import SecretsAccessDeniedError


class SecretsPolicies(TenantRolePolicy):
    """
    Бизнес-правила доступа к секретам тенанта.

    Как и `TeamPolicies` в контексте `team` — решение "может ли актор вообще
    это делать" по identity-контексту вызывающего, до обращения к самим
    секретам. Наследуется от `TenantRolePolicy` (`shared_kernel`), чтобы не
    дублировать разбор `ctx.roles`/`ctx.grants`.
    """

    def can_view_secrets(self, tenant_context: TenantContext, org_slug: str) -> None:
        """
        Читать секреты может любой участник тенанта — достаточно роли VIEWER
        и выше, по прямому членству или по cross-tenant grant'у.

        Raises:
            SecretsAccessDeniedError: если у актора нет вообще никакой роли
                (ни по членству, ни по grant'у) в тенанте org_slug.
        """
        if self.has_membership_role(
            tenant_context, org_slug, TenantRole.VIEWER
        ) or self.has_grant_role(tenant_context, org_slug, TenantRole.VIEWER):
            return
        raise SecretsAccessDeniedError

    def can_manage_secrets(self, tenant_context: TenantContext, org_slug: str) -> None:
        """
        Изменять секреты (писать/удалять) может участник с ролью не ниже
        OPERATOR — VIEWER сюда не допущен.

        Raises:
            SecretsAccessDeniedError: если роль актора в тенанте org_slug
                ниже OPERATOR (или доступа нет вовсе), ни по членству, ни по
                grant'у.
        """
        if self.has_membership_role(
            tenant_context, org_slug, TenantRole.OPERATOR
        ) or self.has_grant_role(tenant_context, org_slug, TenantRole.OPERATOR):
            return
        raise SecretsAccessDeniedError
