from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.team.application.list_team_members.dto import ListTeamMembersInputDTO
from src.team.application.list_team_members.use_case import ListTeamMembersUseCase
from src.team.infrastructure.adapters.inbound.http.list_team_members.presenter import (
    ListTeamMembersPresenter,
)
from src.team.infrastructure.adapters.inbound.http.list_team_members.web_models import (
    TeamMemberWebOutputModel,
)

router = APIRouter()


@router.get('/')
@inject
async def list_team_members(
    slug: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ListTeamMembersUseCase],
    presenter: FromDishka[ListTeamMembersPresenter],
) -> BaseWebOutputModel[list[TeamMemberWebOutputModel]]:
    """Список участников команды тенанта."""
    uc_output = await use_case.execute(
        ListTeamMembersInputDTO(org_slug=slug, tenant_context=tenant_context)
    )
    result = presenter.present(uc_output)
    return BaseWebOutputModel(data=result)
