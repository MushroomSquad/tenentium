from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class RemoveTeamMemberInputDTO:
    org_slug: str
    member_id: str
    tenant_context: TenantContext
