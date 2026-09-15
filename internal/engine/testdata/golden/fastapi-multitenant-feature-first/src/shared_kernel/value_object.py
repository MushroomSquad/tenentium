from dataclasses import dataclass, field
from enum import StrEnum


@dataclass
class TenantContext:
    """Identity-контекст аутентифицированного запроса (claims из JWT)."""

    sub: str
    org_slug: str
    roles: list[str]
    grants: list[str] = field(default_factory=list)


class TenantRole(StrEnum):
    """Роль участника команды тенанта, объявлена от низшей к высшей — порядок значим, см. `all`."""

    VIEWER = 'viewer'
    OPERATOR = 'operator'
    ADMIN = 'admin'

    @classmethod
    def all(cls) -> list['TenantRole']:
        """Все роли тенанта, от низшей к высшей — тот же порядок нужен для сравнения уровней доступа."""
        return list(cls)


class PlatformRole(StrEnum):
    """Роль платформенного персонала, объявлена от низшей к высшей — порядок значим, см. `all`."""

    STAFF = 'staff'
    ADMIN = 'admin'

    @classmethod
    def all(cls) -> list['PlatformRole']:
        """Все платформенные роли, от низшей к высшей — тот же порядок нужен для сравнения уровней доступа."""
        return list(cls)
