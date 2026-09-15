from src.tenancy.application.updatetenant.dto import (
    UpdateTenantInputDTO,
    UpdateTenantOutputDTO,
)
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort


class UpdateTenantUseCase:
    def __init__(
        self,
        tenant_repository: ITenantRepositoryPort,
        tenancy_policies: ITenancyPoliciesPort,
    ) -> None:
        self._tenant_repository = tenant_repository
        self._tenancy_policies = tenancy_policies

    async def execute(self, input_dto: UpdateTenantInputDTO) -> UpdateTenantOutputDTO:
        self._tenancy_policies.can_manage_tenants(input_dto.tenant_context)

        tenant = await self._tenant_repository.update(
            org_slug=input_dto.org_slug,
            display_name=input_dto.display_name,
            plan=input_dto.plan,
            status=input_dto.status,
        )
        return UpdateTenantOutputDTO(
            org_slug=tenant.org_slug,
            display_name=tenant.display_name,
            plan=tenant.plan,
            status=tenant.status,
            created_at=tenant.created_at,
        )
