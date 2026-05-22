from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update

from app.auth.middleware import TenantContext
from app.core.deps import require_platform_admin, require_platform_staff
from app.core.events import log_event
from app.core.provisioning import TenantProvisioner
from app.db.engine import SessionLocal
from app.db.models.event import Event
from app.db.models.tenant import Tenant
from app.secrets.openbao import OpenBaoClient
from app.services.authentik import AuthentikAdminClient

router = APIRouter(prefix="/api/v1/platform", tags=["platform"])


class TenantOut(BaseModel):
    slug: str
    display_name: str
    plan: str
    status: str
    openbao_path: str
    created_at: str


class CreateTenantIn(BaseModel):
    slug: str = Field(..., pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
    display_name: str = Field(..., min_length=2, max_length=255)
    plan: str = Field(default="starter", pattern="^(starter|pro|enterprise)$")


class UpdateTenantIn(BaseModel):
    display_name: str | None = None
    plan: str | None = Field(default=None, pattern="^(starter|pro|enterprise|internal)$")
    status: str | None = Field(default=None, pattern="^(active|suspended)$")


def _tenant_out(tenant: Tenant) -> TenantOut:
    return TenantOut(
        slug=tenant.slug,
        display_name=tenant.display_name,
        plan=tenant.plan,
        status=tenant.status,
        openbao_path=tenant.openbao_path,
        created_at=tenant.created_at.isoformat(),
    )


@router.get("/tenants/", response_model=list[TenantOut])
async def list_tenants(
    ctx: Annotated[TenantContext, Depends(require_platform_staff)],
) -> list[TenantOut]:
    async with SessionLocal() as session:
        rows = (await session.execute(select(Tenant).order_by(Tenant.created_at.desc()))).scalars().all()
        return [_tenant_out(row) for row in rows]


@router.post("/tenants/", response_model=TenantOut, status_code=201)
async def create_tenant(
    body: CreateTenantIn,
    ctx: Annotated[TenantContext, Depends(require_platform_admin)],
) -> TenantOut:
    async with SessionLocal() as session:
        existing = (
            await session.execute(select(Tenant).where(Tenant.slug == body.slug))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=409, detail=f"Tenant '{body.slug}' already exists")

    tenant = await TenantProvisioner().provision(body.slug, body.display_name, body.plan)
    await log_event(
        tenant_id=tenant.id,
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="create",
        resource_type="tenant",
        resource_id=tenant.slug,
        meta={"display_name": tenant.display_name, "plan": tenant.plan},
    )
    return _tenant_out(tenant)


@router.patch("/tenants/{slug}/", response_model=TenantOut)
async def update_tenant(
    slug: str,
    body: UpdateTenantIn,
    ctx: Annotated[TenantContext, Depends(require_platform_admin)],
) -> TenantOut:
    values = body.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(status_code=400, detail="No updatable fields provided")

    async with SessionLocal() as session:
        tenant = (await session.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        await session.execute(update(Tenant).where(Tenant.slug == slug).values(**values))
        await session.commit()
        updated = (await session.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one()

    await log_event(
        tenant_id=updated.id,
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="update",
        resource_type="tenant",
        resource_id=slug,
        meta=values,
    )
    return _tenant_out(updated)


@router.delete("/tenants/{slug}/", status_code=204, response_model=None)
async def delete_tenant(
    slug: str,
    ctx: Annotated[TenantContext, Depends(require_platform_admin)],
) -> None:
    if slug == "platform":
        raise HTTPException(status_code=403, detail="Cannot delete Tenant Zero")

    async with SessionLocal() as session:
        tenant = (await session.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        tenant_id = tenant.id

    await log_event(
        tenant_id=tenant_id,
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="delete",
        resource_type="tenant",
        resource_id=slug,
    )

    await AuthentikAdminClient().delete_tenant_groups(slug)
    OpenBaoClient(slug).delete_tenant_secrets()

    async with SessionLocal() as session:
        await session.execute(delete(Event).where(Event.tenant_id == tenant_id))
        await session.execute(delete(Tenant).where(Tenant.id == tenant_id))
        await session.commit()

