from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class ListSecretsInputDTO:
    org_slug: str
    path: str
    tenant_context: TenantContext


@dataclass(frozen=True, slots=True)
class ListSecretsOutputDTO:
    keys: list[str]
