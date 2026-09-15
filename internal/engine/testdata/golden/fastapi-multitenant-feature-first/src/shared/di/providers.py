"""
The single place every bounded context's Provider is registered.

Every context (including one scaffolded by `generator add-entity`) must
add its Provider here — otherwise its use cases and adapters never reach
the DI container, and FromDishka[...] fails at request time with "no
provider for type X". Unlike the tool this generator replaces, every
provider listed below arrived as a fragment contributed automatically by
the axis/entity that owns it — nothing here is hand-maintained.
"""

from src.shared.db.provider import DbProvider

from src.shared.authentik.provider import AuthentikProvider

from src.shared.auth.provider import AuthProvider

from src.secrets.infrastructure.adapters.outbound.openbao.provider import OpenBAOProvider

from src.secrets.infrastructure.provider import SecretProvider

from src.tenancy.infrastructure.provider import TenancyProvider

from src.team.infrastructure.provider import TeamProvider



def get_providers_list() -> list:
    return [
        DbProvider(),

        AuthentikProvider(),

        AuthProvider(),

        OpenBAOProvider(),

        SecretProvider(),

        TenancyProvider(),

        TeamProvider(),

    ]
