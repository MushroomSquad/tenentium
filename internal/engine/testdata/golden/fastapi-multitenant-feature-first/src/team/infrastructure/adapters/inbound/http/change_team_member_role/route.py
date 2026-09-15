from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.team.application.change_team_member_role.use_case import ChangeTeamMemberRoleUseCase
from src.team.infrastructure.adapters.inbound.http.change_team_member_role.presenter import (
    ChangeTeamMemberRolePresenter,
)
from src.team.infrastructure.adapters.inbound.http.change_team_member_role.web_models import (
    ChangeTeamMemberRoleWebInputModel,
    TeamMemberWebOutputModel,
)

router = APIRouter()


@router.patch('/{member_id}/role/')
@inject
async def change_team_member_role(
    slug: str,
    member_id: str,
    web_input: ChangeTeamMemberRoleWebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ChangeTeamMemberRoleUseCase],
    presenter: FromDishka[ChangeTeamMemberRolePresenter],
) -> BaseWebOutputModel[TeamMemberWebOutputModel]:
    """Меняет роль участника команды тенанта."""
    dto = web_input.as_dto(org_slug=slug, member_id=member_id, tenant_context=tenant_context)
    uc_output = await use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
