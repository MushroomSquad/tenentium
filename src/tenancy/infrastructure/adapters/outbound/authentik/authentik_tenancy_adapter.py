import logging

from src.tenancy.infrastructure.adapters.outbound.authentik.authentik_tenancy_client import (
    AuthentikTenancyClient,
)

logger = logging.getLogger(__name__)

_TENANT_ROLES = ('admin', 'operator', 'viewer')


class AuthentikTenancyAdapter:
    """
    Реализация `IAuthentikTenancyPort`.

    Знает, что тенант в Authentik представлен тремя ролевыми группами
    `{org_slug}:admin`, `{org_slug}:operator`, `{org_slug}:viewer` — та же схема,
    что использует `TenantRolePolicy` для разбора claims из JWT.

    Сам по HTTP не ходит — делегирует `AuthentikTenancyClient`.
    """

    def __init__(self, client: AuthentikTenancyClient) -> None:
        self._client = client

    async def provision_groups(self, org_slug: str) -> None:
        """Создаёт ролевые группы тенанта. Идемпотентен — существующие группы не трогает."""
        for role in _TENANT_ROLES:
            await self._client.get_or_create_group(f'{org_slug}:{role}')

    async def delete_groups(self, org_slug: str) -> None:
        """
        Удаляет все ролевые группы тенанта из Authentik.

        Best-effort: ошибки на отдельных группах логируются и не останавливают
        удаление остальных — снос тенанта не должен блокироваться из-за
        частичного сбоя в Authentik.
        """
        for role in _TENANT_ROLES:
            group_name = f'{org_slug}:{role}'
            try:
                pk = await self._client.find_group_pk(group_name)
                if pk is not None:
                    await self._client.delete_group(pk)
            except Exception as exc:
                logger.warning(
                    'authentik_tenancy_group_delete_failed',
                    extra={'org': org_slug, 'group': group_name, 'error_message': str(exc)},
                )
