from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class DeleteTenantInputDTO:
    org_slug: str
    tenant_context: TenantContext
