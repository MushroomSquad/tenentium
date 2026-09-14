from typing import Protocol


class ITemporalTenancyPort(Protocol):
    """Порт управления Temporal namespace тенанта."""

    async def provision_namespace(self, org_slug: str) -> None:
        """Создаёт Temporal namespace для тенанта. Идемпотентен — не бросает если уже существует."""
        ...

    async def delete_namespace(self, org_slug: str) -> None:
        """Удаляет Temporal namespace тенанта. Best-effort — не бросает при ошибке."""
        ...
