"""
Единственное место, где регистрируются провайдеры всех bounded contexts.

Каждый новый контекст (в т.ч. созданный через `generator/new_context.py`)
должен добавить свой `Provider` в список ниже — иначе его use case'ы и
адаптеры не попадут в DI-контейнер, и `FromDishka[...]` в роутере упадёт
рантайм-ошибкой "нет провайдера для типа X". Это самая частая ошибка при
добавлении контекста вручную — см. docs/ARCHITECTURE.md, раздел про DI.
"""

from src.secrets.infrastructure.adapters.outbound.openbao.provider import OpenBAOProvider
from src.secrets.infrastructure.provider import SecretProvider
from src.shared.auth.provider import AuthProvider
from src.shared.authentik.provider import AuthentikProvider
from src.shared.db.provider import DbProvider
from src.shared.temporal.provider import TemporalProvider
from src.team.infrastructure.provider import TeamProvider
from src.tenancy.infrastructure.provider import TenancyProvider


def get_providers_list() -> list:
    return [
        DbProvider(),
        AuthentikProvider(),
        AuthProvider(),
        TemporalProvider(),
        OpenBAOProvider(),
        SecretProvider(),
        TeamProvider(),
        TenancyProvider(),
    ]
