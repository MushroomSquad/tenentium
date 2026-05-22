import logging

import hvac
from sqlalchemy import select

from app.config import settings
from app.db.engine import SessionLocal
from app.db.models.tenant import Tenant
from app.services.authentik import AuthentikAdminClient

logger = logging.getLogger(__name__)


class TenantProvisioner:
    """Idempotently creates all isolation primitives for a tenant."""

    def __init__(self):
        self.authentik = AuthentikAdminClient()

    async def provision(self, slug: str, display_name: str, plan: str | None = None) -> Tenant:
        logger.info("Provisioning tenant %s", slug)
        await self._provision_authentik(slug)
        self._provision_openbao(slug)
        if settings.enable_temporal:
            await self._provision_temporal(slug)
        return await self._provision_postgres(slug, display_name, plan)

    async def _provision_authentik(self, slug: str) -> None:
        if slug == "platform":
            await self.authentik.ensure_property_mappings()
            provider_pk = await self.authentik.ensure_oauth2_provider()
            await self.authentik.ensure_application(provider_pk)
            roles = ["admin", "staff"]
        else:
            roles = ["admin", "operator", "viewer"]
        for role in roles:
            await self.authentik.get_or_create_group(f"{slug}:{role}")

    def _provision_openbao(self, slug: str) -> None:
        client = hvac.Client(url=settings.openbao_addr, token=settings.openbao_token)
        policy_hcl = (
            f'path "secret/data/{slug}/*" '
            '{ capabilities = ["create","read","update","delete"] }\n'
            f'path "secret/metadata/{slug}/*" '
            '{ capabilities = ["read","list","delete"] }\n'
        )
        client.sys.create_or_update_policy(name=f"{slug}-rw", policy=policy_hcl)

    async def _provision_temporal(self, slug: str) -> None:
        from google.protobuf.duration_pb2 import Duration
        from temporalio.api.workflowservice.v1 import RegisterNamespaceRequest
        from temporalio.client import Client
        from temporalio.service import RPCError

        client = await Client.connect(settings.temporal_host)
        try:
            await client.workflow_service.register_namespace(
                RegisterNamespaceRequest(
                    namespace=slug,
                    workflow_execution_retention_period=Duration(seconds=86400 * 30),
                )
            )
        except RPCError as exc:
            if "already" not in str(exc).lower():
                raise

    async def _provision_postgres(
        self,
        slug: str,
        display_name: str,
        plan: str | None,
    ) -> Tenant:
        async with SessionLocal() as session:
            existing = (
                await session.execute(select(Tenant).where(Tenant.slug == slug))
            ).scalar_one_or_none()
            if existing:
                return existing
            tenant = Tenant(
                slug=slug,
                display_name=display_name,
                plan=plan or ("internal" if slug == "platform" else "starter"),
                status="active",
            )
            session.add(tenant)
            await session.commit()
            await session.refresh(tenant)
            return tenant

