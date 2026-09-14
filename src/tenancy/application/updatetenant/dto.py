from dataclasses import dataclass
from datetime import datetime

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class UpdateTenantInputDTO:
    org_slug: str
    tenant_context: TenantContext
    display_name: str | None = None
    plan: str | None = None
    status: str | None = None


@dataclass(frozen=True, slots=True)
class UpdateTenantOutputDTO:
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime
