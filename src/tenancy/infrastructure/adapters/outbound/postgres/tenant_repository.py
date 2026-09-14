import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from src.tenancy.domain.exceptions import TenantAlreadyExistsError, TenantNotFoundError
from src.tenancy.domain.tenant import Tenant
from src.tenancy.infrastructure.adapters.outbound.postgres.models import TenantModel


class PostgresTenantRepository:
    """
    Реализация `ITenantRepositoryPort` поверх PostgreSQL (SQLAlchemy async).

    В отличие от эталонной реализации (platform-backend, мид-миграционный
    `tenancy`), которая переиспользовала ORM-модель старого флэт-приложения
    (`app.db.models.tenant.Tenant` — модуль, не существующий в этом
    kernel-шаблоне), здесь используется собственная ORM-модель этого
    контекста (`postgres.models.TenantModel`) — контекст самодостаточен.

    Kernel-шаблон не имеет таблиц `servers`/`events`/`integrations` (они
    product-specific и намеренно не портировались, см.
    docs/ARCHITECTURE.md), поэтому `delete()` не делает каскадное ручное
    удаление по ним, как это было в оригинальном роутере старого шаблона —
    продуктовый код, добавляющий тенант-скоуп таблицы поверх этого kernel'а,
    должен либо использовать `ON DELETE CASCADE` по `tenant_id`, либо
    расширить `delete()` здесь.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all(self) -> list[Tenant]:
        result = await self._session.execute(
            sa.select(TenantModel).order_by(TenantModel.created_at.desc())
        )
        return [row.to_entity() for row in result.scalars().all()]

    async def get_by_slug(self, org_slug: str) -> Tenant:
        orm = await self._get_orm_or_none(org_slug)
        if orm is None:
            raise TenantNotFoundError
        return orm.to_entity()

    async def create(self, org_slug: str, display_name: str, plan: str) -> Tenant:
        existing = await self._get_orm_or_none(org_slug)
        if existing is not None:
            raise TenantAlreadyExistsError

        orm = TenantModel(org_slug=org_slug, display_name=display_name, plan=plan)
        self._session.add(orm)
        await self._session.flush()
        await self._session.refresh(orm)
        await self._session.commit()
        return orm.to_entity()

    async def update(
        self,
        org_slug: str,
        display_name: str | None,
        plan: str | None,
        status: str | None,
    ) -> Tenant:
        fields = {
            k: v
            for k, v in {'display_name': display_name, 'plan': plan, 'status': status}.items()
            if v is not None
        }

        orm = await self._get_orm_or_none(org_slug)
        if orm is None:
            raise TenantNotFoundError

        if fields:
            await self._session.execute(
                sa.update(TenantModel).where(TenantModel.org_slug == org_slug).values(**fields)
            )
            await self._session.commit()
            await self._session.refresh(orm)
        return orm.to_entity()

    async def delete(self, org_slug: str) -> None:
        orm = await self._get_orm_or_none(org_slug)
        if orm is None:
            raise TenantNotFoundError

        await self._session.execute(sa.delete(TenantModel).where(TenantModel.id == orm.id))
        await self._session.commit()

    async def _get_orm_or_none(self, org_slug: str) -> TenantModel | None:
        result = await self._session.execute(
            sa.select(TenantModel).where(TenantModel.org_slug == org_slug)
        )
        return result.scalar_one_or_none()
