from src.tenancy.application.gettenant.dto import GetTenantOutputDTO
from src.tenancy.infrastructure.adapters.inbound.http.gettenant.web_models import (
    TenantWebOutputModel,
)


class GetTenantPresenter:
    def present(self, output_dto: GetTenantOutputDTO) -> TenantWebOutputModel:
        return TenantWebOutputModel(
            org_slug=output_dto.org_slug,
            display_name=output_dto.display_name,
            plan=output_dto.plan,
            status=output_dto.status,
            created_at=output_dto.created_at,
        )
