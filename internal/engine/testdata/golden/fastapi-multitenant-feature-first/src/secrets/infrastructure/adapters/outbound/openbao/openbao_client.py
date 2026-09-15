import logging

import hvac

from src.secrets.infrastructure.adapters.outbound.openbao.error_translation import (
    translate_errors,
)

logger = logging.getLogger(__name__)


class OpenBaoClient:
    """Tenant-scoped client for OpenBao (Vault-compatible API)."""

    def __init__(self, client: hvac.Client):
        self._client = client

    @translate_errors
    def _read(self, path: str, *, raise_on_deleted_version: bool = False) -> dict:
        resp = self._client.secrets.kv.v2.read_secret_version(
            path=path, mount_point='secret', raise_on_deleted_version=raise_on_deleted_version
        )
        return resp['data']['data']

    @translate_errors
    def _write(self, path: str, data: dict) -> None:
        self._client.secrets.kv.v2.create_or_update_secret(
            path=path, secret=data, mount_point='secret'
        )

    def read_integration(self, org_slug: str, integration_type: str) -> dict:
        return self._read(f'{org_slug}/integrations/{integration_type}')

    def write_integration(self, org_slug: str, integration_type: str, data: dict) -> None:
        self._write(f'{org_slug}/integrations/{integration_type}', data)

    def read_ops(self, org_slug: str, path: str) -> dict:
        return self._read(f'{org_slug}/ops/{path}')

    def write_ops(self, org_slug: str, path: str, data: dict) -> None:
        self._write(f'{org_slug}/ops/{path}', data)

    def read_config(self, org_slug: str, key: str) -> dict:
        return self._read(f'{org_slug}/config/{key}')

    def write_config(self, org_slug: str, key: str, data: dict) -> None:
        self._write(f'{org_slug}/config/{key}', data)

    @translate_errors
    def _list(self, path: str) -> list[str]:
        resp = self._client.secrets.kv.v2.list_secrets(path=path, mount_point='secret')
        return resp.get('data', {}).get('keys', [])

    def list_path(self, path: str) -> list[str]:
        """List keys at path. Returns [] if path doesn't exist. Folder keys end with '/'."""
        return self._list(path)

    def read_secret(self, path: str) -> dict | None:
        """Read latest version of a secret. Returns None if not found."""
        return self._read(path, raise_on_deleted_version=True)

    @translate_errors
    def write_secret(self, path: str, data: dict) -> None:
        self._client.secrets.kv.v2.create_or_update_secret(
            path=path, secret=data, mount_point='secret'
        )

    @translate_errors
    def delete_secret(self, path: str) -> None:
        """Delete all versions + metadata."""
        self._client.secrets.kv.v2.delete_metadata_and_all_versions(
            path=path, mount_point='secret'
        )

    def delete_tenant_secrets(self, org_slug: str) -> None:
        """
        Удаляет все секреты и политику тенанта.

        Best-effort: ошибки не поднимаются наружу (вызывающий код не должен
        блокировать снос тенанта из-за проблем с OpenBao), но логируются как
        warning, чтобы осиротевшие секреты/политики не терялись незаметно.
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
                        'openbao_tenant_secret_delete_failed',
                        extra={'org': org_slug, 'path': path, 'error_message': str(exc)},
                    )
        except Exception as exc:
            logger.warning(
                'openbao_tenant_secrets_list_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )
        try:
            self._client.sys.delete_policy(name=f'{org_slug}-rw')
        except Exception as exc:
            logger.warning(
                'openbao_tenant_policy_delete_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )
