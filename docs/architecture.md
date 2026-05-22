# Multitenant Core Architecture

## Boundary

The template contains only the platform kernel:

- tenant registry;
- Tenant Zero bootstrap;
- Authentik identity, role groups, and JWT claims;
- RBAC dependencies for platform and tenant routes;
- OpenBao tenant secret namespace;
- optional Temporal namespace provisioning hook;
- tenant CRUD, tenant users, and tenant secrets APIs.

Product features should be built as tenant-scoped modules on top of this kernel.

## Tenant Zero

`platform` is the first tenant and is created during application startup. It uses
the same `TenantProvisioner` as regular tenants. The only special behavior is who
calls it: startup creates `platform`, while `POST /api/v1/platform/tenants/`
creates customer/application tenants.

Tenant Zero roles:

- `platform:admin`: full platform administration and access to every tenant.
- `platform:staff`: read-level platform administration plus explicit grants.

## Authentik Contract

Authentik group names are the authorization source:

```text
platform:admin
platform:staff
acme:admin
acme:operator
acme:viewer
grant:acme:operator
```

The Authentik OAuth2 provider receives three custom scope mappings:

- `org`: first non-grant group prefix, for example `acme`;
- `roles`: all direct role groups, for example `["acme:admin"]`;
- `grants`: grant groups without the `grant:` prefix, for example
  `["acme:operator"]`.

The backend does not query Authentik on every request. It validates the JWT with
Authentik JWKS and builds a `TenantContext`.

## RBAC Rules

Tenant roles are ordered:

```text
viewer < operator < admin
```

Access is allowed when one of these is true:

- caller is `platform:admin`;
- caller belongs to the same tenant and has a sufficient direct role;
- caller is from `platform` and has a sufficient cross-tenant grant.

Use:

```python
require_viewer = make_require_tenant_role("viewer")
require_operator = make_require_tenant_role("operator")
require_admin = make_require_tenant_role("admin")
```

on routes whose path includes `{slug}`.

## OpenBao Contract

OpenBao uses KV v2 at mount `secret`. Every secret path is tenant-prefixed:

```text
secret/data/{slug}/...
secret/metadata/{slug}/...
```

`TenantProvisioner` creates a `{slug}-rw` policy scoped to those paths. Application
code should still call `OpenBaoClient.scoped_path(slug, relative_path)` before any
secret operation so route input cannot escape the tenant namespace.

## Adding Product Modules

New modules should follow this shape:

```python
router = APIRouter(prefix="/api/v1/{slug}/things")
require_operator = make_require_tenant_role("operator")

@router.post("/")
async def create_thing(slug: str, ctx: Annotated[TenantContext, Depends(require_operator)]):
    ...
```

Database rows that belong to a tenant should store `tenant_id` and never rely only
on URL slugs for persistence. OpenBao references should store relative paths, not
full `secret/data/...` paths.

