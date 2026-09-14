from src.team.application.list_team_members.dto import ListTeamMembersOutputDTO
from src.team.infrastructure.adapters.inbound.http.list_team_members.web_models import (
    TeamMemberWebOutputModel,
)


class ListTeamMembersPresenter:
    def present(self, output_dto: ListTeamMembersOutputDTO) -> list[TeamMemberWebOutputModel]:
        return [
            TeamMemberWebOutputModel(
                id=member.id,
                username=member.username,
                email=member.email,
                name=member.name,
                is_active=member.is_active,
                role=member.role,
            )
            for member in output_dto.members
        ]
