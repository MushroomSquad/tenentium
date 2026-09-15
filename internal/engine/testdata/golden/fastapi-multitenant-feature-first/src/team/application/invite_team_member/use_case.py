from src.team.application.invite_team_member.dto import (
    InviteTeamMemberInputDTO,
    InviteTeamMemberOutputDTO,
)
from src.team.domain.ports.team_policies import ITeamPoliciesPort
from src.team.domain.ports.team_repository import ITeamRepositoryPort
from src.team.domain.team_member import TeamMember


class InviteTeamMemberUseCase:
    def __init__(
        self,
        team_repository: ITeamRepositoryPort,
        team_policies: ITeamPoliciesPort,
    ) -> None:
        self._team_repository = team_repository
        self._team_policies = team_policies

    async def execute(self, input_dto: InviteTeamMemberInputDTO) -> InviteTeamMemberOutputDTO:
        """Приглашает участника в команду тенанта."""
        self._team_policies.can_manage_team(input_dto.tenant_context, input_dto.org_slug)

        member = TeamMember(
            username=input_dto.username,
            email=input_dto.email,
            name=input_dto.name,
            is_active=True,
            role=input_dto.role,
        )
        saved_member = await self._team_repository.add_member(input_dto.org_slug, member)
        return InviteTeamMemberOutputDTO(
            id=saved_member.id,
            username=saved_member.username,
            email=saved_member.email,
            name=saved_member.name,
            is_active=saved_member.is_active,
            role=saved_member.role,
        )
