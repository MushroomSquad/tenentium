from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.team.infrastructure.adapters.inbound.http.get_current_user.presenter import (
    GetCurrentUserPresenter,
)
from src.team.infrastructure.adapters.inbound.http.get_current_user.web_models import (
    CurrentUserWebOutputModel,
)

router = APIRouter()


@router.get('/me/')
@inject
async def get_current_user(
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    presenter: FromDishka[GetCurrentUserPresenter],
) -> BaseWebOutputModel[CurrentUserWebOutputModel]:
    """Идентификационные данные текущего пользователя из его токена."""
    result = presenter.present(tenant_context)
    return result.as_web_output()
