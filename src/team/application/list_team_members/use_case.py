from src.team.application.list_team_members.dto import (
    ListTeamMembersInputDTO,
    ListTeamMembersOutputDTO,
    TeamMemberDTO,
)
from src.team.domain.ports.team_policies import ITeamPoliciesPort
from src.team.domain.ports.team_repository import ITeamRepositoryPort


class ListTeamMembersUseCase:
    def __init__(
        self,
        team_repository: ITeamRepositoryPort,
        team_policies: ITeamPoliciesPort,
    ) -> None:
        self._team_repository = team_repository
        self._team_policies = team_policies

    async def execute(self, input_dto: ListTeamMembersInputDTO) -> ListTeamMembersOutputDTO:
        """Список участников команды тенанта."""
        self._team_policies.can_view_team(input_dto.tenant_context, input_dto.org_slug)

        members = await self._team_repository.list_members(input_dto.org_slug)
        return ListTeamMembersOutputDTO(
            members=[
                TeamMemberDTO(
                    id=member.id,
                    username=member.username,
                    email=member.email,
                    name=member.name,
                    is_active=member.is_active,
                    role=member.role,
                )
                for member in members
            ]
        )
