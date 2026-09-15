from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.secrets.application.read_secret.dto import ReadSecretInputDTO
from src.secrets.application.read_secret.use_case import ReadSecretUseCase
from src.secrets.infrastructure.adapters.inbound.http.read_secret.presenter import (
    ReadSecretPresenter,
)
from src.secrets.infrastructure.adapters.inbound.http.read_secret.web_models import (
    SecretWebOutputModel,
)
from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext

router = APIRouter()


@router.get('/{path:path}')
@inject
async def read_secret(
    slug: str,
    path: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ReadSecretUseCase],
    presenter: FromDishka[ReadSecretPresenter],
) -> BaseWebOutputModel[SecretWebOutputModel]:
    """Читает секрет по пути."""
    uc_output = use_case.execute(
        ReadSecretInputDTO(org_slug=slug, path=path, tenant_context=tenant_context)
    )
    result = presenter.present(uc_output)
    return result.as_web_output()
