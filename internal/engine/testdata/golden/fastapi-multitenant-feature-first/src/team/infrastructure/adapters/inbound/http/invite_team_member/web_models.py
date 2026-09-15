from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext, TenantRole
from src.team.application.invite_team_member.dto import InviteTeamMemberInputDTO


class InviteTeamMemberWebInputModel(BaseWebInputModel):
    username: str
    email: str
    name: str
    role: TenantRole

    def as_dto(self, org_slug: str, tenant_context: TenantContext) -> InviteTeamMemberInputDTO:
        return InviteTeamMemberInputDTO(
            org_slug=org_slug,
            username=self.username,
            email=self.email,
            name=self.name,
            role=self.role,
            tenant_context=tenant_context,
        )


class TeamMemberWebOutputModel(BaseResponseDataModel):
    id: str
    username: str
    email: str
    name: str
    is_active: bool
    role: TenantRole
