from src.team.application.change_team_member_role.dto import (
    ChangeTeamMemberRoleInputDTO,
    ChangeTeamMemberRoleOutputDTO,
)
from src.team.domain.ports.team_policies import ITeamPoliciesPort
from src.team.domain.ports.team_repository import ITeamRepositoryPort


class ChangeTeamMemberRoleUseCase:
    def __init__(
        self,
        team_repository: ITeamRepositoryPort,
        team_policies: ITeamPoliciesPort,
    ) -> None:
        self._team_repository = team_repository
        self._team_policies = team_policies

    async def execute(
        self, input_dto: ChangeTeamMemberRoleInputDTO
    ) -> ChangeTeamMemberRoleOutputDTO:
        """Меняет роль участника команды тенанта."""
        self._team_policies.can_manage_team(input_dto.tenant_context, input_dto.org_slug)

        members = await self._team_repository.list_members(input_dto.org_slug)
        self._team_policies.can_change_role(members, input_dto.member_id, input_dto.role)

        await self._team_repository.update_member_role(
            input_dto.org_slug, input_dto.member_id, input_dto.role
        )
        member = await self._team_repository.get_member(input_dto.org_slug, input_dto.member_id)
        return ChangeTeamMemberRoleOutputDTO(
            id=member.id,
            username=member.username,
            email=member.email,
            name=member.name,
            is_active=member.is_active,
            role=member.role,
        )
