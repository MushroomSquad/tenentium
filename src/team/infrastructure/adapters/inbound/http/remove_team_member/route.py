from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared_kernel.value_object import TenantContext
from src.team.application.remove_team_member.dto import RemoveTeamMemberInputDTO
from src.team.application.remove_team_member.use_case import RemoveTeamMemberUseCase

router = APIRouter()


@router.delete('/{member_id}/', status_code=204, response_model=None)
@inject
async def remove_team_member(
    slug: str,
    member_id: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[RemoveTeamMemberUseCase],
) -> None:
    """Убирает участника из команды тенанта."""
    await use_case.execute(
        RemoveTeamMemberInputDTO(
            org_slug=slug, member_id=member_id, tenant_context=tenant_context
        )
    )
