from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.shared.db.base.models import BaseDBModel, Timestamp
from src.tenancy.domain.tenant import Tenant


class TenantModel(BaseDBModel, Timestamp):
    """
    ORM-модель тенанта.

    `org_slug` — доменный идентификатор тенанта (не `id`, который здесь —
    техническая суррогатная PK из `BaseDBModel`, наружу не отдаётся).
    `Timestamp` даёт `created_at`/`updated_at` — домену `Tenant` нужен
    только `created_at`.
    """

    __tablename__ = 'tenants'

    org_slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    plan: Mapped[str] = mapped_column(String(32), nullable=False, default='starter')
    status: Mapped[str] = mapped_column(String(32), nullable=False, default='active')

    def to_entity(self) -> Tenant:
        return Tenant(
            org_slug=self.org_slug,
            display_name=self.display_name,
            plan=self.plan,
            status=self.status,
            created_at=self.created_at,
        )
