from src.tenancy.application.provisiontenant.dto import (
    ProvisionTenantInputDTO,
    ProvisionTenantOutputDTO,
)
from src.tenancy.domain.ports.authentik import IAuthentikTenancyPort
from src.tenancy.domain.ports.openbao import IOpenBaoTenancyPort
from src.tenancy.domain.ports.temporal import ITemporalTenancyPort
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort


class ProvisionTenantUseCase:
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
        input_dto: ProvisionTenantInputDTO,
    ) -> ProvisionTenantOutputDTO:
        """
        Провижинит тенант: роли в Authentik, политику в OpenBao, Temporal
        namespace, затем создаёт запись в БД. Порядок намеренный — запись в
        БД создаётся последней, только когда внешние системы уже готовы
        принимать тенанта (иначе БД знала бы о тенанте, для которого нет
        ни ролей, ни секретного неймспейса).
        """
        self._tenancy_policies.can_manage_tenants(input_dto.tenant_context)

        await self._authentik.provision_groups(input_dto.org_slug)
        await self._openbao.provision_policy(input_dto.org_slug)
        await self._temporal.provision_namespace(input_dto.org_slug)
        tenant = await self._tenant_repository.create(
            org_slug=input_dto.org_slug,
            display_name=input_dto.display_name,
            plan=input_dto.plan,
        )
        return ProvisionTenantOutputDTO(
            org_slug=tenant.org_slug,
            display_name=tenant.display_name,
            plan=tenant.plan,
            status=tenant.status,
            created_at=tenant.created_at,
        )
