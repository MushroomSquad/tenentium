from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.gettenant.dto import GetTenantInputDTO
from src.tenancy.application.gettenant.use_case import GetTenantUseCase
from src.tenancy.infrastructure.adapters.inbound.http.gettenant.presenter import (
    GetTenantPresenter,
)
from src.tenancy.infrastructure.adapters.inbound.http.gettenant.web_models import (
    TenantWebOutputModel,
)

router = APIRouter()


@router.get('/{slug}/')
@inject
async def get_tenant(
    slug: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[GetTenantUseCase],
    presenter: FromDishka[GetTenantPresenter],
) -> BaseWebOutputModel[TenantWebOutputModel]:
    """Данные одного тенанта. Доступно платформенному персоналу (platform:staff и выше)."""
    uc_output = await use_case.execute(
        GetTenantInputDTO(org_slug=slug, tenant_context=tenant_context)
    )
    result = presenter.present(uc_output)
    return result.as_web_output()
