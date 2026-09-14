from src.shared.authentik.models import BaseAuthentikModel
from src.shared_kernel.value_object import TenantRole
from src.team.domain.team_member import TeamMember


class AuthentikGroupRefModel(BaseAuthentikModel):
    """Ссылка на группу внутри `groups_obj` пользователя — только то, что нужно для определения роли."""

    name: str


class AuthentikUserModel(BaseAuthentikModel):
    """Пользователь Authentik — ответ `/core/users/`, `/core/users/{id}/` и элементы `users_obj` групп."""

    pk: int
    username: str
    email: str
    name: str
    is_active: bool = True
    groups_obj: list[AuthentikGroupRefModel] = []

    def to_entity(self, role: TenantRole) -> TeamMember:
        """Роль не хранится в самом пользователе Authentik — приходит от вызывающего (из какой группы он взят)."""
        return TeamMember(
            id=str(self.pk),
            username=self.username,
            email=self.email,
            name=self.name,
            is_active=self.is_active,
            role=role,
        )


class AuthentikGroupModel(BaseAuthentikModel):
    """Группа Authentik — ответ `/core/groups/` (список/создание, без состава участников)."""

    pk: str
    name: str


class AuthentikGroupDetailModel(BaseAuthentikModel):
    """Группа Authentik с составом участников — ответ `/core/groups/{pk}/`."""

    pk: str
    name: str
    users_obj: list[AuthentikUserModel] = []
