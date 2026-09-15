from typing import Protocol

from src.tenancy.domain.tenant import Tenant


class ITenantRepositoryPort(Protocol):
    """Порт хранилища тенантов."""

    async def list_all(self) -> list[Tenant]:
        """Все тенанты, отсортированные по дате создания (новые первые)."""
        ...

    async def get_by_slug(self, org_slug: str) -> Tenant:
        """Тенант по org_slug. Raises TenantNotFoundError если не найден."""
        ...

    async def create(self, org_slug: str, display_name: str, plan: str) -> Tenant:
        """Создаёт тенант в БД. Raises TenantAlreadyExistsError если slug занят."""
        ...

    async def update(
        self,
        org_slug: str,
        display_name: str | None,
        plan: str | None,
        status: str | None,
    ) -> Tenant:
        """Обновляет поля тенанта. None-поля игнорируются. Raises TenantNotFoundError если не найден."""
        ...

    async def delete(self, org_slug: str) -> None:
        """Удаляет тенант. Raises TenantNotFoundError если не найден."""
        ...
