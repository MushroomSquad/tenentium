from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.listtenants.dto import ListTenantsInputDTO
from src.tenancy.application.listtenants.use_case import ListTenantsUseCase
from src.tenancy.infrastructure.adapters.inbound.http.listtenants.presenter import (
    ListTenantsPresenter,
)
from src.tenancy.infrastructure.adapters.inbound.http.listtenants.web_models import (
    TenantWebOutputModel,
)

router = APIRouter()


@router.get('/')
@inject
async def list_tenants(
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ListTenantsUseCase],
    presenter: FromDishka[ListTenantsPresenter],
) -> BaseWebOutputModel[list[TenantWebOutputModel]]:
    """Список тенантов. Доступно платформенному персоналу (platform:staff и выше)."""
    uc_output = await use_case.execute(ListTenantsInputDTO(tenant_context=tenant_context))
    result = presenter.present(uc_output)
    return BaseWebOutputModel(data=result)
