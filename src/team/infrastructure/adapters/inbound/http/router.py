from fastapi import APIRouter

from src.team.infrastructure.adapters.inbound.http.change_team_member_role.route import (
    router as change_team_member_role_router,
)
from src.team.infrastructure.adapters.inbound.http.get_current_user.route import (
    router as get_current_user_router,
)
from src.team.infrastructure.adapters.inbound.http.invite_team_member.route import (
    router as invite_team_member_router,
)
from src.team.infrastructure.adapters.inbound.http.list_team_members.route import (
    router as list_team_members_router,
)
from src.team.infrastructure.adapters.inbound.http.remove_team_member.route import (
    router as remove_team_member_router,
)

router = APIRouter(tags=['team'])

users_router = APIRouter(prefix='/{slug}/users')
users_router.include_router(list_team_members_router)
users_router.include_router(invite_team_member_router)
users_router.include_router(change_team_member_role_router)
users_router.include_router(remove_team_member_router)

router.include_router(users_router)
router.include_router(get_current_user_router)
