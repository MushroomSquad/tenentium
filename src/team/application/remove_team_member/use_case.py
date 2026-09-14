from src.team.application.remove_team_member.dto import RemoveTeamMemberInputDTO
from src.team.domain.ports.team_policies import ITeamPoliciesPort
from src.team.domain.ports.team_repository import ITeamRepositoryPort


class RemoveTeamMemberUseCase:
    def __init__(
        self,
        team_repository: ITeamRepositoryPort,
        team_policies: ITeamPoliciesPort,
    ) -> None:
        self._team_repository = team_repository
        self._team_policies = team_policies

    async def execute(self, input_dto: RemoveTeamMemberInputDTO) -> None:
        """Убирает участника из команды тенанта."""
        self._team_policies.can_manage_team(input_dto.tenant_context, input_dto.org_slug)

        members = await self._team_repository.list_members(input_dto.org_slug)
        self._team_policies.can_remove_member(members, input_dto.member_id)

        await self._team_repository.remove_member(input_dto.org_slug, input_dto.member_id)
