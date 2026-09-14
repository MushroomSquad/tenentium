from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.updatetenant.use_case import UpdateTenantUseCase
from src.tenancy.infrastructure.adapters.inbound.http.updatetenant.presenter import (
    UpdateTenantPresenter,
)
from src.tenancy.infrastructure.adapters.inbound.http.updatetenant.web_models import (
    TenantWebOutputModel,
    UpdateTenantWebInputModel,
)

router = APIRouter()


@router.patch('/{slug}/')
@inject
async def update_tenant(
    slug: str,
    web_input: UpdateTenantWebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[UpdateTenantUseCase],
    presenter: FromDishka[UpdateTenantPresenter],
) -> BaseWebOutputModel[TenantWebOutputModel]:
    """Обновляет метаданные тенанта (display_name/plan/status). Требует platform:admin."""
    dto = web_input.as_dto(org_slug=slug, tenant_context=tenant_context)
    uc_output = await use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
