from src.tenancy.application.gettenant.dto import GetTenantInputDTO, GetTenantOutputDTO
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort


class GetTenantUseCase:
    def __init__(
        self,
        tenant_repository: ITenantRepositoryPort,
        tenancy_policies: ITenancyPoliciesPort,
    ) -> None:
        self._tenant_repository = tenant_repository
        self._tenancy_policies = tenancy_policies

    async def execute(self, input_dto: GetTenantInputDTO) -> GetTenantOutputDTO:
        self._tenancy_policies.can_view_tenants(input_dto.tenant_context)

        tenant = await self._tenant_repository.get_by_slug(
            input_dto.org_slug
        )  # raises if not found
        return GetTenantOutputDTO(
            org_slug=tenant.org_slug,
            display_name=tenant.display_name,
            plan=tenant.plan,
            status=tenant.status,
            created_at=tenant.created_at,
        )
