from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.team.application.invite_team_member.use_case import InviteTeamMemberUseCase
from src.team.infrastructure.adapters.inbound.http.invite_team_member.presenter import (
    InviteTeamMemberPresenter,
)
from src.team.infrastructure.adapters.inbound.http.invite_team_member.web_models import (
    InviteTeamMemberWebInputModel,
    TeamMemberWebOutputModel,
)

router = APIRouter()


@router.post('/', status_code=201)
@inject
async def invite_team_member(
    slug: str,
    web_input: InviteTeamMemberWebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[InviteTeamMemberUseCase],
    presenter: FromDishka[InviteTeamMemberPresenter],
) -> BaseWebOutputModel[TeamMemberWebOutputModel]:
    """Приглашает участника в команду тенанта."""
    dto = web_input.as_dto(org_slug=slug, tenant_context=tenant_context)
    uc_output = await use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
