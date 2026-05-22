import secrets
import string
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth.middleware import TenantContext
from app.core.deps import make_require_tenant_role
from app.core.events import log_event
from app.db.engine import SessionLocal
from app.db.models.tenant import Tenant
from app.services.authentik import AuthentikAdminClient

router = APIRouter(tags=["users"])

require_tenant_admin = make_require_tenant_role("admin")
require_tenant_viewer = make_require_tenant_role("viewer")


def _gen_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%"
    return "".join(secrets.choice(alphabet) for _ in range(length))


class TenantUserOut(BaseModel):
    pk: int
    username: str
    email: str
    name: str
    is_active: bool
    role: str


class InviteUserIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    email: str = Field(..., min_length=3)
    name: str = ""
    role: str = Field(..., pattern="^(admin|operator|viewer|staff)$")


class InviteUserOut(BaseModel):
    pk: int
    username: str
    role: str
    is_new: bool
    initial_password: str | None


class ChangeRoleIn(BaseModel):
    role: str = Field(..., pattern="^(admin|operator|viewer|staff)$")


async def _tenant_id(slug: str) -> str | None:
    async with SessionLocal() as session:
        tenant = (await session.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none()
        return tenant.id if tenant else None


@router.get("/api/v1/{slug}/users/", response_model=list[TenantUserOut])
async def list_users(
    slug: str,
    ctx: Annotated[TenantContext, Depends(require_tenant_viewer)],
) -> list[TenantUserOut]:
    users = await AuthentikAdminClient().list_tenant_users(slug)
    return [TenantUserOut(**user) for user in users]


@router.post("/api/v1/{slug}/users/", response_model=InviteUserOut, status_code=201)
async def invite_user(
    slug: str,
    body: InviteUserIn,
    ctx: Annotated[TenantContext, Depends(require_tenant_admin)],
) -> InviteUserOut:
    client = AuthentikAdminClient()
    user = await client.get_user_by_username(body.username)
    is_new = user is None
    initial_password = None
    if is_new:
        user = await client.create_user(body.username, body.email, body.name)
        initial_password = _gen_password()
        await client.set_user_password(user["pk"], initial_password)

    group = await client.get_or_create_group(f"{slug}:{body.role}")
    await client.add_user_to_group(group["pk"], user["pk"])
    await log_event(
        tenant_id=await _tenant_id(slug),
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="invite",
        resource_type="user",
        resource_id=str(user["pk"]),
        meta={"username": user["username"], "role": body.role, "is_new": is_new},
    )
    return InviteUserOut(
        pk=user["pk"],
        username=user["username"],
        role=body.role,
        is_new=is_new,
        initial_password=initial_password,
    )


@router.patch("/api/v1/{slug}/users/{user_pk}/role/", response_model=TenantUserOut)
async def change_role(
    slug: str,
    user_pk: int,
    body: ChangeRoleIn,
    ctx: Annotated[TenantContext, Depends(require_tenant_admin)],
) -> TenantUserOut:
    client = AuthentikAdminClient()
    for role in ["admin", "operator", "viewer", "staff"]:
        group_pk = await client.get_user_role_group_pk(slug, role)
        if group_pk:
            try:
                await client.remove_user_from_group(group_pk, user_pk)
            except Exception:
                pass
    group = await client.get_or_create_group(f"{slug}:{body.role}")
    await client.add_user_to_group(group["pk"], user_pk)
    data = await client._get(f"/core/users/{user_pk}/")
    await log_event(
        tenant_id=await _tenant_id(slug),
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="change_role",
        resource_type="user",
        resource_id=str(user_pk),
        meta={"role": body.role},
    )
    return TenantUserOut(
        pk=data["pk"],
        username=data["username"],
        email=data.get("email", ""),
        name=data.get("name", ""),
        is_active=data.get("is_active", True),
        role=body.role,
    )


@router.delete("/api/v1/{slug}/users/{user_pk}/", status_code=204, response_model=None)
async def remove_user(
    slug: str,
    user_pk: int,
    ctx: Annotated[TenantContext, Depends(require_tenant_admin)],
) -> None:
    client = AuthentikAdminClient()
    removed = False
    for role in ["admin", "operator", "viewer", "staff"]:
        group_pk = await client.get_user_role_group_pk(slug, role)
        if group_pk:
            try:
                await client.remove_user_from_group(group_pk, user_pk)
                removed = True
            except Exception:
                pass
    if not removed:
        raise HTTPException(status_code=404, detail="User not found in tenant")
    await log_event(
        tenant_id=await _tenant_id(slug),
        actor_sub=ctx.sub,
        actor_org=ctx.org_slug,
        action="remove",
        resource_type="user",
        resource_id=str(user_pk),
    )

