from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext, TenantRole


@dataclass(frozen=True, slots=True)
class ListTeamMembersInputDTO:
    org_slug: str
    tenant_context: TenantContext


@dataclass(frozen=True, slots=True)
class TeamMemberDTO:
    id: str
    username: str
    email: str
    name: str
    is_active: bool
    role: TenantRole


@dataclass(frozen=True, slots=True)
class ListTeamMembersOutputDTO:
    members: list[TeamMemberDTO]
