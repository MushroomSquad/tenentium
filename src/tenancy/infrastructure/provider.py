from dishka import Provider, Scope, provide, provide_all

from src.shared.temporal.temporal_settings import get_temporal_settings
from src.tenancy.application.deletetenant.use_case import DeleteTenantUseCase
from src.tenancy.application.gettenant.use_case import GetTenantUseCase
from src.tenancy.application.listtenants.use_case import ListTenantsUseCase
from src.tenancy.application.provisiontenant.use_case import ProvisionTenantUseCase
from src.tenancy.application.updatetenant.use_case import UpdateTenantUseCase
from src.tenancy.domain.policies import TenancyPolicies
from src.tenancy.domain.ports.authentik import IAuthentikTenancyPort
from src.tenancy.domain.ports.openbao import IOpenBaoTenancyPort
from src.tenancy.domain.ports.temporal import ITemporalTenancyPort
from src.tenancy.domain.ports.tenancy_policies import ITenancyPoliciesPort
from src.tenancy.domain.ports.tenant_repository import ITenantRepositoryPort
from src.tenancy.infrastructure.adapters.outbound.authentik.authentik_tenancy_adapter import (
    AuthentikTenancyAdapter,
)
from src.tenancy.infrastructure.adapters.outbound.authentik.authentik_tenancy_client import (
    AuthentikTenancyClient,
)
from src.tenancy.infrastructure.adapters.outbound.openbao.openbao_tenancy_adapter import (
    OpenBaoTenancyAdapter,
)
from src.tenancy.infrastructure.adapters.outbound.postgres.tenant_repository import (
    PostgresTenantRepository,
)
from src.tenancy.infrastructure.adapters.outbound.temporal.temporal_tenancy_adapter import (
    NullTemporalTenancyAdapter,
    TemporalTenancyAdapter,
)

# Читается один раз при импорте модуля (синхронная pydantic-settings, не
# требует DI) — определяет, какую реализацию ITemporalTenancyPort
# зарегистрировать ниже. См. докстринг TenancyProvider про то, почему это
# решается на уровне регистрации провайдера, а не внутри адаптера.
_temporal_settings = get_temporal_settings()


class TenancyProvider(Provider):
    """
    DI-провайдер контекста `tenancy`.

    Два отличия от эталонной реализации (platform-backend, где `tenancy` —
    мид-миграционный контекст):

    1. `get_temporal_client` там был `@provide(scope=Scope.APP)` методом
       ЭТОГО провайдера с висячим импортом `app.temporal.client.get_temporal_client`
       (модуль, не существующий в этом шаблоне — типичный follow-up долг
       после переноса кода в новую структуру). Здесь `temporalio.client.Client`
       строится отдельным `shared.temporal.provider.TemporalProvider`
       (Scope.APP, зарегистрирован в `shared.di.providers.get_providers_list`),
       а этот провайдер только ЗАВИСИТ от него — граф DI ацикличен и явен.

    2. `ITemporalTenancyPort` регистрируется УСЛОВНО, в зависимости от
       `TEMPORAL_ENABLED` (см. `_temporal_settings` выше): если Temporal
       выключен, регистрируется `NullTemporalTenancyAdapter` — провайдер
       для него не объявляет зависимость на `Client`, поэтому dishka вообще
       не пытается достучаться до Temporal (`Client.connect` ни разу не
       вызывается). Если бы `Client` был параметром провайдера всегда,
       dishka пришлось бы его резолвить перед каждым вызовом (и, значит,
       подключаться к Temporal), даже когда сам адаптер его не использует.
    """

    scope = Scope.REQUEST

    policies = provide(TenancyPolicies, provides=ITenancyPoliciesPort)

    repository = provide(PostgresTenantRepository, provides=ITenantRepositoryPort)

    authentik_client = provide(AuthentikTenancyClient)
    authentik_adapter = provide(AuthentikTenancyAdapter, provides=IAuthentikTenancyPort)

    openbao_adapter = provide(OpenBaoTenancyAdapter, provides=IOpenBaoTenancyPort)

    if _temporal_settings.enabled:
        temporal_adapter = provide(TemporalTenancyAdapter, provides=ITemporalTenancyPort)
    else:

        @provide
        def get_temporal_adapter(self) -> ITemporalTenancyPort:
            return NullTemporalTenancyAdapter()

    use_cases = provide_all(
        ProvisionTenantUseCase,
        DeleteTenantUseCase,
        UpdateTenantUseCase,
        ListTenantsUseCase,
        GetTenantUseCase,
    )
