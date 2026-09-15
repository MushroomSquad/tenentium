from src.shared_kernel.value_object import TenantRole
from src.team.domain.exceptions import TeamMemberNotFound


class TeamMember:
    """Участник команды тенанта. Идентичность и данные владеются внешним Authentik."""

    def __init__(
        self,
        *,
        id: str | None = None,
        username: str,
        email: str,
        name: str,
        is_active: bool,
        role: TenantRole,
    ) -> None:
        self._id = id
        self._username = username
        self._email = email
        self._name = name
        self._is_active = is_active
        self._role = role

    @property
    def id(self) -> str:
        if self._id is None:
            raise TeamMemberNotFound
        return self._id

    @property
    def username(self) -> str:
        return self._username

    @property
    def email(self) -> str:
        return self._email

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def role(self) -> TenantRole:
        return self._role

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TeamMember):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)
