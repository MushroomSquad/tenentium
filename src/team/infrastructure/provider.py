from dishka import Provider, Scope, provide, provide_all

from src.team.application.change_team_member_role.use_case import ChangeTeamMemberRoleUseCase
from src.team.application.invite_team_member.use_case import InviteTeamMemberUseCase
from src.team.application.list_team_members.use_case import ListTeamMembersUseCase
from src.team.application.remove_team_member.use_case import RemoveTeamMemberUseCase
from src.team.domain.policies import TeamPolicies
from src.team.domain.ports.team_policies import ITeamPoliciesPort
from src.team.domain.ports.team_repository import ITeamRepositoryPort
from src.team.infrastructure.adapters.inbound.http.change_team_member_role.presenter import (
    ChangeTeamMemberRolePresenter,
)
from src.team.infrastructure.adapters.inbound.http.get_current_user.presenter import (
    GetCurrentUserPresenter,
)
from src.team.infrastructure.adapters.inbound.http.invite_team_member.presenter import (
    InviteTeamMemberPresenter,
)
from src.team.infrastructure.adapters.inbound.http.list_team_members.presenter import (
    ListTeamMembersPresenter,
)
from src.team.infrastructure.adapters.outbound.authentik.authentik_team_repository import (
    AuthentikTeamRepository,
)
from src.team.infrastructure.adapters.outbound.authentik.authentik_users_groups_client import (
    AuthentikUsersGroupsClient,
)


class TeamProvider(Provider):
    scope = Scope.REQUEST

    policies = provide(TeamPolicies, provides=ITeamPoliciesPort)

    users_groups_client = provide(AuthentikUsersGroupsClient)

    repository = provide(AuthentikTeamRepository, provides=ITeamRepositoryPort)

    use_cases = provide_all(
        ListTeamMembersUseCase,
        InviteTeamMemberUseCase,
        ChangeTeamMemberRoleUseCase,
        RemoveTeamMemberUseCase,
    )

    presenters = provide_all(
        ListTeamMembersPresenter,
        InviteTeamMemberPresenter,
        ChangeTeamMemberRolePresenter,
        GetCurrentUserPresenter,
    )
