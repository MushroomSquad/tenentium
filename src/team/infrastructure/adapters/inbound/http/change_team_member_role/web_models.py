from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext, TenantRole
from src.team.application.change_team_member_role.dto import ChangeTeamMemberRoleInputDTO


class ChangeTeamMemberRoleWebInputModel(BaseWebInputModel):
    role: TenantRole

    def as_dto(
        self, org_slug: str, member_id: str, tenant_context: TenantContext
    ) -> ChangeTeamMemberRoleInputDTO:
        return ChangeTeamMemberRoleInputDTO(
            org_slug=org_slug,
            member_id=member_id,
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
