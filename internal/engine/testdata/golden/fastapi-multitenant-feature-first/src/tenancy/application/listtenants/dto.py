from dataclasses import dataclass
from datetime import datetime

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class ListTenantsInputDTO:
    tenant_context: TenantContext


@dataclass(frozen=True, slots=True)
class TenantDTO:
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ListTenantsOutputDTO:
    tenants: list[TenantDTO]
