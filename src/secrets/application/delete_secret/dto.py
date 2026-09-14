from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class DeleteSecretInputDTO:
    org_slug: str
    path: str
    tenant_context: TenantContext
