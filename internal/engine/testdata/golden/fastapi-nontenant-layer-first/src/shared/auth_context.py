from typing import Protocol


class AuthContext(Protocol):
    """Structural shape every auth adapter's request context satisfies.

    Used by entities that want to stay adapter-agnostic (see the generic
    `_scaffold` entity template) — a type hint against this Protocol
    accepts `tenancy/on`'s `TenantContext` or `auth/self-hosted`'s own
    context object with no inheritance required on either side.
    """

    sub: str
    org_slug: str
    roles: list[str]
    grants: list[str]
