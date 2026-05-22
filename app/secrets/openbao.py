import hvac

from app.config import settings


class OpenBaoClient:
    """Tenant-scoped OpenBao KV v2 client."""

    def __init__(self, slug: str):
        self._slug = slug
        self._client = hvac.Client(url=settings.openbao_addr, token=settings.openbao_token)

    @staticmethod
    def scoped_path(slug: str, path: str = "") -> str:
        clean = path.strip("/").replace("..", "")
        return f"{slug}/{clean}" if clean else slug

    def read_secret(self, path: str) -> dict | None:
        try:
            response = self._client.secrets.kv.v2.read_secret_version(
                path=path,
                mount_point="secret",
                raise_on_deleted_version=True,
            )
            return response["data"]["data"]
        except Exception:
            return None

    def write_secret(self, path: str, data: dict) -> None:
        self._client.secrets.kv.v2.create_or_update_secret(
            path=path,
            secret=data,
            mount_point="secret",
        )

    def list_path(self, path: str) -> list[str]:
        try:
            response = self._client.secrets.kv.v2.list_secrets(path=path, mount_point="secret")
            return response.get("data", {}).get("keys", [])
        except Exception:
            return []

    def delete_secret(self, path: str) -> None:
        self._client.secrets.kv.v2.delete_metadata_and_all_versions(
            path=path,
            mount_point="secret",
        )

    def delete_tenant_secrets(self) -> None:
        try:
            response = self._client.secrets.kv.v2.list_secrets(path=self._slug, mount_point="secret")
            for key in response.get("data", {}).get("keys", []):
                self.delete_secret(f"{self._slug}/{key.rstrip('/')}")
        except Exception:
            pass
        try:
            self._client.sys.delete_policy(name=f"{self._slug}-rw")
        except Exception:
            pass

