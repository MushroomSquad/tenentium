from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query

from src.secrets.application.list_secrets.dto import ListSecretsInputDTO
from src.secrets.application.list_secrets.use_case import ListSecretsUseCase
from src.secrets.infrastructure.adapters.inbound.http.list_secrets.presenter import (
    ListSecretsPresenter,
)
from src.secrets.infrastructure.adapters.inbound.http.list_secrets.web_models import (
    SecretKeysWebOutputModel,
)
from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext

router = APIRouter()


@router.get('/')
@inject
async def list_secrets(
    slug: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[ListSecretsUseCase],
    presenter: FromDishka[ListSecretsPresenter],
    path: str = Query(default='', description='Под-путь внутри неймспейса тенанта'),
) -> BaseWebOutputModel[SecretKeysWebOutputModel]:
    """Список ключей секретов по пути: имена подпапок (с завершающим /) и имена секретов."""
    uc_output = use_case.execute(
        ListSecretsInputDTO(org_slug=slug, path=path, tenant_context=tenant_context)
    )
    result = presenter.present(uc_output)
    return result.as_web_output()
