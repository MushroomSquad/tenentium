from src.shared_kernel.value_object import TenantContext
from src.team.infrastructure.adapters.inbound.http.get_current_user.web_models import (
    CurrentUserWebOutputModel,
)


class GetCurrentUserPresenter:
    def present(self, tenant_context: TenantContext) -> CurrentUserWebOutputModel:
        return CurrentUserWebOutputModel(
            sub=tenant_context.sub,
            org_slug=tenant_context.org_slug,
            roles=tenant_context.roles,
            grants=tenant_context.grants,
        )
