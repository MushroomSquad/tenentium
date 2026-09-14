from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext, TenantRole


@dataclass(frozen=True, slots=True)
class ChangeTeamMemberRoleInputDTO:
    org_slug: str
    member_id: str
    role: TenantRole
    tenant_context: TenantContext


@dataclass(frozen=True, slots=True)
class ChangeTeamMemberRoleOutputDTO:
    id: str
    username: str
    email: str
    name: str
    is_active: bool
    role: TenantRole
