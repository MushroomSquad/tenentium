from src.tenancy.application.deletetenant.dto import DeleteTenantInputDTO
from src.tenancy.domain.ports.authentik import IAuthentikTenancyPort
from src.tenancy.domain.ports.openbao import IOpenBaoTenancyPort
from src.tenancy.domain.ports.temporal import ITemporalTenancyPort
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort


class DeleteTenantUseCase:
    def __init__(
        self,
        tenant_repository: ITenantRepositoryPort,
        authentik: IAuthentikTenancyPort,
        openbao: IOpenBaoTenancyPort,
        temporal: ITemporalTenancyPort,
        tenancy_policies: ITenancyPoliciesPort,
    ) -> None:
        self._tenant_repository = tenant_repository
        self._authentik = authentik
        self._openbao = openbao
        self._temporal = temporal
        self._tenancy_policies = tenancy_policies

    async def execute(
        self,
        input_dto: DeleteTenantInputDTO,
    ) -> None:
        # NOTE: в эталонной реализации (platform-backend, мид-миграционный
        # `tenancy`) здесь был вызов `can_delete_tenant(tenant_context)` без
        # `org_slug` — при сигнатуре политики `can_delete_tenant(ctx, org_slug)`
        # это TypeError на любом вызове. Здесь вызов исправлен.
        self._tenancy_policies.can_delete_tenant(input_dto.tenant_context, input_dto.org_slug)

        tenant = await self._tenant_repository.get_by_slug(
            input_dto.org_slug
        )  # raises if not found

        await self._authentik.delete_groups(input_dto.org_slug)  # best-effort
        await self._openbao.delete_policy(input_dto.org_slug)  # best-effort
        await self._temporal.delete_namespace(input_dto.org_slug)  # best-effort
        await self._tenant_repository.delete(tenant.org_slug)
