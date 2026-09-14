import logging

import hvac

logger = logging.getLogger(__name__)


class OpenBaoTenancyAdapter:
    """
    Реализация `IOpenBaoTenancyPort`.

    Отвечает за инициализацию и деструкцию пространства тенанта в OpenBao:
    политику `{org_slug}-rw` и путь `secret/data/{org_slug}/*`.

    Использует hvac напрямую (sync SDK) — операции с политиками не требуют
    async, hvac не предоставляет async API.
    """

    def __init__(self, client: hvac.Client) -> None:
        self._client = client

    async def provision_policy(self, org_slug: str) -> None:
        """
        Создаёт или обновляет политику `{org_slug}-rw` в OpenBao.

        Идемпотентен: `create_or_update_policy` перезапишет существующую политику
        с тем же именем — повторный вызов безопасен.
        """
        policy_name = f'{org_slug}-rw'
        policy_hcl = (
            f'path "secret/data/{org_slug}/*" '
            '{ capabilities = ["create","read","update","delete"] }\n'
            f'path "secret/metadata/{org_slug}/*" '
            '{ capabilities = ["read","list"] }\n'
        )
        try:
            self._client.sys.create_or_update_policy(name=policy_name, policy=policy_hcl)
        except Exception as exc:
            logger.warning(
                'openbao_tenancy_policy_provision_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )

    async def delete_policy(self, org_slug: str) -> None:
        """
        Удаляет все секреты и политику тенанта из OpenBao.

        Best-effort: ошибки на отдельных секретах логируются и не останавливают
        чистку — снос тенанта не должен блокироваться из-за проблем с OpenBao.
        """
        try:
            list_resp = self._client.secrets.kv.v2.list_secrets(
                path=org_slug, mount_point='secret'
            )
            for key in list_resp.get('data', {}).get('keys', []):
                path = f'{org_slug}/{key.rstrip("/")}'
                try:
                    self._client.secrets.kv.v2.delete_metadata_and_all_versions(
                        path=path, mount_point='secret'
                    )
                except Exception as exc:
                    logger.warning(
                        'openbao_tenancy_secret_delete_failed',
                        extra={'org': org_slug, 'path': path, 'error_message': str(exc)},
                    )
        except Exception as exc:
            logger.warning(
                'openbao_tenancy_secrets_list_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )

        try:
            self._client.sys.delete_policy(name=f'{org_slug}-rw')
        except Exception as exc:
            logger.warning(
                'openbao_tenancy_policy_delete_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )
