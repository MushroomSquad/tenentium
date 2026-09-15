import logging

logger = logging.getLogger(__name__)


class NullTemporalTenancyAdapter:
    """
    No-op реализация `ITemporalTenancyPort` для окружений без Temporal
    (`TEMPORAL_ENABLED=false` в конфигурации Temporal-интеграции).

    Позволяет использовать kernel-шаблон без поднятого Temporal вообще —
    провижининг/снос тенанта просто пропускает этот шаг.
    """

    async def provision_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_provision_skipped', extra={'org': org_slug})

    async def delete_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_delete_skipped', extra={'org': org_slug})
