from src.team.application.invite_team_member.dto import InviteTeamMemberOutputDTO
from src.team.infrastructure.adapters.inbound.http.invite_team_member.web_models import (
    TeamMemberWebOutputModel,
)


class InviteTeamMemberPresenter:
    def present(self, output_dto: InviteTeamMemberOutputDTO) -> TeamMemberWebOutputModel:
        return TeamMemberWebOutputModel(
            id=output_dto.id,
            username=output_dto.username,
            email=output_dto.email,
            name=output_dto.name,
            is_active=output_dto.is_active,
            role=output_dto.role,
        )
