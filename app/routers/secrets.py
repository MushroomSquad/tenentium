from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth.middleware import TenantContext
from app.core.deps import make_require_tenant_role
from app.secrets.openbao import OpenBaoClient

router = APIRouter(prefix="/api/v1/{slug}/secrets", tags=["secrets"])

require_viewer = make_require_tenant_role("viewer")
require_operator = make_require_tenant_role("operator")


class SecretWrite(BaseModel):
    data: dict[str, str]


class SecretOut(BaseModel):
    path: str
    data: dict[str, str]


@router.get("/", response_model=list[str])
async def list_secrets(
    slug: str,
    path: str = Query(default=""),
    ctx: Annotated[TenantContext, Depends(require_viewer)] = None,
) -> list[str]:
    bao = OpenBaoClient(slug)
    return bao.list_path(OpenBaoClient.scoped_path(slug, path))


@router.get("/{path:path}", response_model=SecretOut)
async def read_secret(
    slug: str,
    path: str,
    ctx: Annotated[TenantContext, Depends(require_viewer)] = None,
) -> SecretOut:
    bao = OpenBaoClient(slug)
    data = bao.read_secret(OpenBaoClient.scoped_path(slug, path))
    if data is None:
        raise HTTPException(status_code=404, detail="Secret not found")
    return SecretOut(path=path, data=data)


@router.put("/{path:path}", response_model=SecretOut)
async def write_secret(
    slug: str,
    path: str,
    body: SecretWrite,
    ctx: Annotated[TenantContext, Depends(require_operator)] = None,
) -> SecretOut:
    bao = OpenBaoClient(slug)
    bao.write_secret(OpenBaoClient.scoped_path(slug, path), body.data)
    return SecretOut(path=path, data=body.data)


@router.delete("/{path:path}", status_code=204, response_model=None)
async def delete_secret(
    slug: str,
    path: str,
    ctx: Annotated[TenantContext, Depends(require_operator)] = None,
) -> None:
    OpenBaoClient(slug).delete_secret(OpenBaoClient.scoped_path(slug, path))

