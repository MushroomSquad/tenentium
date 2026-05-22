from fastapi import Depends, HTTPException, status

from app.auth.middleware import TenantContext, get_current_tenant

_ROLE_ORDER = ["viewer", "operator", "admin"]


def require_platform_admin(ctx: TenantContext = Depends(get_current_tenant)) -> TenantContext:
    if ctx.org_slug != "platform" or "platform:admin" not in ctx.roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform admin required")
    return ctx


def require_platform_staff(ctx: TenantContext = Depends(get_current_tenant)) -> TenantContext:
    if ctx.org_slug != "platform" or not any(
        role in ctx.roles for role in ["platform:admin", "platform:staff"]
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform staff required")
    return ctx


def make_require_tenant_role(min_role: str):
    if min_role not in _ROLE_ORDER:
        raise ValueError(f"Unknown tenant role: {min_role}")

    def _dep(slug: str, ctx: TenantContext = Depends(get_current_tenant)) -> TenantContext:
        if ctx.org_slug == "platform" and "platform:admin" in ctx.roles:
            return ctx

        if ctx.org_slug == slug:
            for role in ctx.roles:
                if role.startswith(f"{slug}:") and _role_satisfies(role, min_role):
                    return ctx

        if ctx.org_slug == "platform":
            for grant in ctx.grants:
                if grant.startswith(f"{slug}:") and _role_satisfies(grant, min_role):
                    return ctx

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    return _dep


def _role_satisfies(role_name: str, min_role: str) -> bool:
    role = role_name.split(":", 1)[1]
    return role in _ROLE_ORDER and _ROLE_ORDER.index(role) >= _ROLE_ORDER.index(min_role)


require_tenant_viewer = make_require_tenant_role("viewer")
require_tenant_operator = make_require_tenant_role("operator")
require_tenant_admin = make_require_tenant_role("admin")

