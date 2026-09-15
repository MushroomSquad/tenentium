from src.tenancy.application.listtenants.dto import (
    ListTenantsInputDTO,
    ListTenantsOutputDTO,
    TenantDTO,
)
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort


class ListTenantsUseCase:
    def __init__(
        self,
        tenant_repository: ITenantRepositoryPort,
        tenancy_policies: ITenancyPoliciesPort,
    ) -> None:
        self._tenant_repository = tenant_repository
        self._tenancy_policies = tenancy_policies

    async def execute(
        self,
        input_dto: ListTenantsInputDTO,
    ) -> ListTenantsOutputDTO:
        self._tenancy_policies.can_view_tenants(input_dto.tenant_context)

        tenants = await self._tenant_repository.list_all()
        return ListTenantsOutputDTO(
            tenants=[
                TenantDTO(
                    org_slug=t.org_slug,
                    display_name=t.display_name,
                    plan=t.plan,
                    status=t.status,
                    created_at=t.created_at,
                )
                for t in tenants
            ]
        )
