from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.middleware import TenantContext, get_current_tenant

router = APIRouter(prefix="/api/v1", tags=["me"])


@router.get("/me/")
async def me(ctx: Annotated[TenantContext, Depends(get_current_tenant)]) -> dict:
    return {
        "sub": ctx.sub,
        "org": ctx.org_slug,
        "roles": ctx.roles,
        "grants": ctx.grants,
    }

