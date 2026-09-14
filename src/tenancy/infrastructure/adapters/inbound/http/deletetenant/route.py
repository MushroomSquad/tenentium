from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.deletetenant.dto import DeleteTenantInputDTO
from src.tenancy.application.deletetenant.use_case import DeleteTenantUseCase

router = APIRouter()


@router.delete('/{slug}/', status_code=204, response_model=None)
@inject
async def delete_tenant(
    slug: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[DeleteTenantUseCase],
) -> None:
    """Удаляет тенант (метаданные + best-effort чистка Authentik/OpenBao/Temporal). Требует platform:admin."""
    await use_case.execute(
        DeleteTenantInputDTO(org_slug=slug, tenant_context=tenant_context)
    )
