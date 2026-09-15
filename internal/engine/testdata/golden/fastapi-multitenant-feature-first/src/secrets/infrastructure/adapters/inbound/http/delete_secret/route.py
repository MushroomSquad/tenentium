from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.secrets.application.delete_secret.dto import DeleteSecretInputDTO
from src.secrets.application.delete_secret.use_case import DeleteSecretUseCase
from src.shared.auth.http.dependencies import authenticate_request
from src.shared_kernel.value_object import TenantContext

router = APIRouter()


@router.delete('/{path:path}', status_code=204, response_model=None)
@inject
async def delete_secret(
    slug: str,
    path: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[DeleteSecretUseCase],
) -> None:
    """Удаляет секрет по пути."""
    use_case.execute(
        DeleteSecretInputDTO(
            org_slug=slug,
            path=path,
            tenant_context=tenant_context,
        )
    )
