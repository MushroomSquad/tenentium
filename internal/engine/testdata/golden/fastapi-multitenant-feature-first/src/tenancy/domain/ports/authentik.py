from typing import Protocol


class IAuthentikTenancyPort(Protocol):
    """Порт управления группами тенанта в Authentik."""

    async def provision_groups(self, org_slug: str) -> None:
        """Создаёт группы ролей тенанта: {org_slug}:admin, :operator, :viewer."""
        ...

    async def delete_groups(self, org_slug: str) -> None:
        """Удаляет все группы тенанта из Authentik. Best-effort — не бросает при ошибке."""
        ...
