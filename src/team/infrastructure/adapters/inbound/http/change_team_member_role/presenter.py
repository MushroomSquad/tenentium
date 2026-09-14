from src.team.application.change_team_member_role.dto import ChangeTeamMemberRoleOutputDTO
from src.team.infrastructure.adapters.inbound.http.change_team_member_role.web_models import (
    TeamMemberWebOutputModel,
)


class ChangeTeamMemberRolePresenter:
    def present(self, output_dto: ChangeTeamMemberRoleOutputDTO) -> TeamMemberWebOutputModel:
        return TeamMemberWebOutputModel(
            id=output_dto.id,
            username=output_dto.username,
            email=output_dto.email,
            name=output_dto.name,
            is_active=output_dto.is_active,
            role=output_dto.role,
        )
