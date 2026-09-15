from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.secrets.application.write_secret.dto import WriteSecretInputDTO
from src.secrets.application.write_secret.use_case import WriteSecretUseCase
from src.secrets.infrastructure.adapters.inbound.http.write_secret.presenter import (
    WriteSecretPresenter,
)
from src.secrets.infrastructure.adapters.inbound.http.write_secret.web_models import (
    SecretWebOutputModel,
    SecretWriteWebInputModel,
)
from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext

router = APIRouter()


@router.put('/{path:path}', status_code=200)
@inject
async def write_secret(
    slug: str,
    path: str,
    web_input: SecretWriteWebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[WriteSecretUseCase],
    presenter: FromDishka[WriteSecretPresenter],
) -> BaseWebOutputModel[SecretWebOutputModel]:
    """Записывает секрет по пути."""
    dto: WriteSecretInputDTO = web_input.as_dto(
        org_slug=slug,
        path=path,
        tenant_context=tenant_context,
    )
    uc_output = use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
