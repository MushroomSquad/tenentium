from typing import Protocol


class IOpenBaoTenancyPort(Protocol):
    """Порт управления политиками тенанта в OpenBao."""

    async def provision_policy(self, org_slug: str) -> None:
        """Создаёт политику {org_slug}-rw с доступом к secret/data/{org_slug}/*."""
        ...

    async def delete_policy(self, org_slug: str) -> None:
        """Удаляет политику и секреты тенанта. Best-effort — не бросает при ошибке."""
        ...
