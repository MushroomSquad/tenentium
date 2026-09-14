"""
Создание таблиц БД при старте приложения.

Этот kernel-шаблон сознательно не тащит Alembic (см. README.md, раздел
"Почему без Alembic") — единственная таблица (`tenants`) создаётся через
`BaseDBModel.metadata.create_all` при старте, идемпотентно (`checkfirst`
внутри `create_all` по умолчанию). Продуктовый код, выросший поверх этого
шаблона и обзаведшийся реальной схемой миграций, должен заменить это на
`alembic upgrade head` в процессе деплоя.
"""

from sqlalchemy.ext.asyncio import AsyncEngine

from src.shared.db.base.models import BaseDBModel


async def init_models(engine: AsyncEngine) -> None:
    # Импорт нужен, чтобы ORM-модели зарегистрировались в BaseDBModel.metadata
    # до вызова create_all — иначе таблица не будет создана.
    from src.tenancy.infrastructure.adapters.outbound.postgres.models import (  # noqa: F401
        TenantModel,
    )

    async with engine.begin() as conn:
        await conn.run_sync(BaseDBModel.metadata.create_all)
