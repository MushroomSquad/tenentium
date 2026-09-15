from src.tenancy.application.listtenants.dto import ListTenantsOutputDTO
from src.tenancy.infrastructure.adapters.inbound.http.listtenants.web_models import (
    TenantWebOutputModel,
)


class ListTenantsPresenter:
    def present(self, output_dto: ListTenantsOutputDTO) -> list[TenantWebOutputModel]:
        return [
            TenantWebOutputModel(
                org_slug=tenant.org_slug,
                display_name=tenant.display_name,
                plan=tenant.plan,
                status=tenant.status,
                created_at=tenant.created_at,
            )
            for tenant in output_dto.tenants
        ]
