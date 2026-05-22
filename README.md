# Multitenant Core Template

Minimal FastAPI template for a tenant-aware backend that uses Authentik for identity,
OpenBao for tenant-scoped secrets, PostgreSQL for metadata, and optional Temporal
namespaces for workflow isolation.

This project was extracted from the Platform codebase as a reusable core. It keeps
the multitenant primitives and removes product-specific modules such as servers,
runbooks, delivery, observability, VPN, and UI.

## Core Model

- `platform` is Tenant Zero. It is provisioned on startup and represents platform
  administration.
- Authentik groups are the source of roles:
  - `platform:admin`
  - `platform:staff`
  - `{tenant}:admin`
  - `{tenant}:operator`
  - `{tenant}:viewer`
- Cross-tenant access is represented by Authentik groups named
  `grant:{tenant}:{role}`. Authentik maps these to JWT `grants` values like
  `{tenant}:{role}`.
- JWTs must contain:
  - `org`: current tenant slug
  - `roles`: direct Authentik role groups
  - `grants`: cross-tenant grants for platform staff/admin users
- OpenBao KV v2 paths are always tenant-prefixed: `secret/data/{tenant}/...`.
- `TenantProvisioner` is idempotent and can safely run on startup or API tenant
  creation.

## API Surface

- `POST /api/v1/auth/token/` - exchange user credentials for an Authentik JWT.
- `POST /api/v1/auth/refresh/` - refresh access token.
- `GET /api/v1/me/` - inspect authenticated tenant context.
- `GET /api/v1/platform/tenants/` - list tenants, platform staff/admin only.
- `POST /api/v1/platform/tenants/` - create and provision tenant, platform admin only.
- `PATCH /api/v1/platform/tenants/{slug}/` - update tenant metadata.
- `DELETE /api/v1/platform/tenants/{slug}/` - delete tenant metadata and best-effort
  Authentik/OpenBao cleanup.
- `GET /api/v1/{slug}/users/` - list tenant users.
- `POST /api/v1/{slug}/users/` - create/invite tenant user.
- `PATCH /api/v1/{slug}/users/{user_pk}/role/` - change tenant role.
- `DELETE /api/v1/{slug}/users/{user_pk}/` - remove user from tenant groups.
- `GET /api/v1/{slug}/secrets/` - list OpenBao keys inside tenant namespace.
- `GET /api/v1/{slug}/secrets/{path}` - read a tenant secret.
- `PUT /api/v1/{slug}/secrets/{path}` - write a tenant secret.
- `DELETE /api/v1/{slug}/secrets/{path}` - delete a tenant secret.

## Quick Start

1. Copy `.env.example` to `.env` and fill secrets.
2. Start infrastructure:

```bash
docker compose up -d postgres redis authentik-server authentik-worker openbao
```

3. The template runs OpenBao in dev mode. `OPENBAO_TOKEN` from `.env` is used as
   the root token.
4. Start the API:

```bash
uvicorn app.main:app --reload
```

The API provisions Tenant Zero (`platform`) during FastAPI startup.

## Files

- `app/core/provisioning.py` - idempotent tenant provisioning.
- `app/core/deps.py` - platform and tenant RBAC dependencies.
- `app/auth/middleware.py` - JWT verification and `TenantContext`.
- `app/services/authentik.py` - Authentik Admin API client.
- `app/secrets/openbao.py` - tenant-scoped OpenBao KV v2 client.
- `app/routers/platform.py` - Tenant Zero tenant management.
- `app/routers/users.py` - tenant user/group management.
- `app/routers/secrets.py` - tenant-scoped secret browser API.
- `docs/architecture.md` - extracted architecture notes.
