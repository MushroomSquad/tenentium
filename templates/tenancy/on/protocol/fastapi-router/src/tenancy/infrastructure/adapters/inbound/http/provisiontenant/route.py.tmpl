from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.provisiontenant.use_case import ProvisionTenantUseCase
from src.tenancy.infrastructure.adapters.inbound.http.provisiontenant.presenter import (
    ProvisionTenantPresenter,
)
from src.tenancy.infrastructure.adapters.inbound.http.provisiontenant.web_models import (
    ProvisionTenantWebInputModel,
    TenantWebOutputModel,
)

router = APIRouter()


@router.post('/', status_code=201)
@inject
async def provision_tenant(
    web_input: ProvisionTenantWebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ProvisionTenantUseCase],
    presenter: FromDishka[ProvisionTenantPresenter],
) -> BaseWebOutputModel[TenantWebOutputModel]:
    """Создаёт и провижинит новый тенант. Требует platform:admin."""
    dto = web_input.as_dto(tenant_context=tenant_context)
    uc_output = await use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
