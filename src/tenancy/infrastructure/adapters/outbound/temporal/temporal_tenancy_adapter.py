import logging

from temporalio.client import Client

logger = logging.getLogger(__name__)


class TemporalTenancyAdapter:
    """
    Реализация `ITemporalTenancyPort`.

    Управляет Temporal namespace тенанта: создание при провижининге,
    удаление при деструкции.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    async def provision_namespace(self, org_slug: str) -> None:
        """
        Создаёт Temporal namespace для тенанта.

        Идемпотентен: если namespace уже зарегистрирован — молча возвращает.
        Retention period — 30 дней (соответствует оригинальному провижинингу).
        """
        from google.protobuf.duration_pb2 import Duration
        from temporalio.api.workflowservice.v1 import RegisterNamespaceRequest
        from temporalio.service import RPCError

        try:
            await self._client.workflow_service.register_namespace(
                RegisterNamespaceRequest(
                    namespace=org_slug,
                    workflow_execution_retention_period=Duration(seconds=86400 * 30),
                )
            )
        except RPCError as exc:
            msg = str(exc).lower()
            if 'already registered' in msg or 'namespace already exists' in msg:
                return
            raise

    async def delete_namespace(self, org_slug: str) -> None:
        """
        Удаляет Temporal namespace тенанта.

        Best-effort: ошибки логируются и не поднимаются наружу — не все версии
        Temporal поддерживают DeleteNamespace, и снос тенанта не должен
        блокироваться из-за этого.
        """
        from temporalio.api.operatorservice.v1 import DeleteNamespaceRequest
        from temporalio.service import RPCError

        try:
            await self._client.operator_service.delete_namespace(
                DeleteNamespaceRequest(namespace=org_slug)
            )
        except (RPCError, Exception) as exc:
            logger.warning(
                'temporal_tenancy_namespace_delete_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )


class NullTemporalTenancyAdapter:
    """
    No-op реализация `ITemporalTenancyPort` для окружений без Temporal
    (`TEMPORAL_ENABLED=false`, см. `shared.temporal.temporal_settings`).

    Позволяет использовать kernel-шаблон без поднятого Temporal вообще —
    провижининг/снос тенанта просто пропускает этот шаг.
    """

    async def provision_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_provision_skipped', extra={'org': org_slug})

    async def delete_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_delete_skipped', extra={'org': org_slug})
