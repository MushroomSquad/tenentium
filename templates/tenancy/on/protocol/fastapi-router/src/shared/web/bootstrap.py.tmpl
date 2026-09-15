"""Провижининг Tenant Zero (`platform`) при старте приложения."""

import asyncio
import logging

from src.shared.di.app_root_provider import application_root_provider
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.provisiontenant.dto import ProvisionTenantInputDTO
from src.tenancy.application.provisiontenant.use_case import ProvisionTenantUseCase
from src.tenancy.domain.exceptions import TenantAlreadyExistsError

logger = logging.getLogger(__name__)

# Синтетический системный актор: на старте приложения нет вызывающего с JWT,
# но провижининг Tenant Zero должен пройти через ТЕ ЖЕ бизнес-правила
# (TenancyPolicies.can_manage_tenants), что и обычное создание тенанта —
# platform:admin у ProvisionTenantUseCase не отличает "живого" админа от
# системного бутстрапа, поэтому дублировать провижининг отдельным путём не
# нужно (см. docs/ARCHITECTURE.md, раздел "Tenant Zero").
_SYSTEM_CONTEXT = TenantContext(
    sub='system',
    org_slug='platform',
    roles=['platform:admin'],
    grants=[],
)


async def provision_tenant_zero(max_attempts: int = 10) -> None:
    """
    Идемпотентно провижинит тенант `platform` через ProvisionTenantUseCase.

    Ретраит с экспоненциальной паузой (макс. 60с) — на старте docker-compose
    Authentik/OpenBao/PostgreSQL могут быть ещё не готовы принимать запросы.
    `TenantAlreadyExistsError` — успешный терминальный случай (уже
    провижинили на предыдущем запуске), не повод для повторных попыток.
    """
    for attempt in range(max_attempts):
        try:
            async with application_root_provider() as request_container:
                use_case = await request_container.get(ProvisionTenantUseCase)
                await use_case.execute(
                    ProvisionTenantInputDTO(
                        org_slug='platform',
                        display_name='Platform Admin',
                        plan='internal',
                        tenant_context=_SYSTEM_CONTEXT,
                    )
                )
            logger.info('tenant_zero_provisioned')
            return
        except TenantAlreadyExistsError:
            logger.info('tenant_zero_already_provisioned')
            return
        except Exception as exc:  # noqa: BLE001 - бутстрап не должен падать процессом
            wait = min(2**attempt, 60)
            logger.warning(
                'tenant_zero_provisioning_failed',
                extra={'error_message': str(exc), 'attempt': attempt, 'duration_ms': wait * 1000},
            )
            await asyncio.sleep(wait)
    logger.error('tenant_zero_provisioning_failed_permanently')
