from datetime import datetime


class Tenant:
    """Тенант платформы. Идентичность — org_slug, хранится в PostgreSQL."""

    def __init__(
        self,
        *,
        org_slug: str,
        display_name: str,
        plan: str,
        status: str,
        created_at: datetime,
    ) -> None:
        self._org_slug = org_slug
        self._display_name = display_name
        self._plan = plan
        self._status = status
        self._created_at = created_at

    @property
    def org_slug(self) -> str:
        return self._org_slug

    @property
    def display_name(self) -> str:
        return self._display_name

    @property
    def plan(self) -> str:
        return self._plan

    @property
    def status(self) -> str:
        return self._status

    @property
    def created_at(self) -> datetime:
        return self._created_at

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Tenant):
            return NotImplemented
        return self._org_slug == other._org_slug

    def __hash__(self) -> int:
        return hash(self._org_slug)
