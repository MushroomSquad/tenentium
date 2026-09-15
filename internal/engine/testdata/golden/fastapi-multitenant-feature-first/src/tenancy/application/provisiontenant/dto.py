from dataclasses import dataclass
from datetime import datetime

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class ProvisionTenantInputDTO:
    org_slug: str
    display_name: str
    plan: str
    tenant_context: TenantContext


@dataclass(frozen=True, slots=True)
class ProvisionTenantOutputDTO:
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime
