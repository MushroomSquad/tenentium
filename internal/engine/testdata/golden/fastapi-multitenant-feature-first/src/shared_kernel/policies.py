from typing import ClassVar

from src.shared_kernel.value_object import PlatformRole, TenantContext, TenantRole


class RoleHierarchyPolicy[R]:
    """
    Проверка иерархии ролей по заранее заданному порядку — от низшей к высшей.

    `_ORDER` в наследниках задаёт сам порядок: индекс роли в списке и есть
    её уровень. `_ROLE_ENUM` — enum-класс этой роли, нужен, чтобы по сырой
    строке из `ctx.roles`/`ctx.grants` восстановить роль и провалидировать её.
    """

    _ORDER: ClassVar[list] = []
    _ROLE_ENUM: ClassVar[type] = object

    def meets_minimum(self, role: R, minimum: R) -> bool:
        """Проверяет, что role не ниже minimum по этой иерархии (сравнение по индексу в `_ORDER`)."""
        return self._ORDER.index(role) >= self._ORDER.index(minimum)

    def meets_minimum_in(self, entries: list[str], prefix: str, minimum: R) -> bool:
        """
        Ищет среди entries запись вида `"{prefix}{role}"` (так Authentik кодирует
        членство в группе — `"platform:admin"`, `"{slug}:operator"` и т.п.) и
        проверяет, что роль после префикса не ниже minimum.

        Общий разбор и для платформенных ролей (`ctx.roles` с префиксом
        `"platform:"`), и для тенантных (`ctx.roles`/`ctx.grants` с префиксом
        `"{slug}:"`) — отличаются только префикс и `_ROLE_ENUM` у наследника.
        Возвращает `False`, если совпадений нет или роль после `:` не входит
        в `_ROLE_ENUM` — так неизвестный формат не роняет код `ValueError`,
        а просто не даёт доступа.
        """
        for entry in entries:
            if entry.startswith(prefix):
                value = entry[len(prefix):]
                if value in self._ROLE_ENUM and self.meets_minimum(
                    self._ROLE_ENUM(value), minimum
                ):
                    return True
        return False


class PlatformRolePolicy(RoleHierarchyPolicy[PlatformRole]):
    """
    Иерархия ролей платформенного персонала (staff < admin).

    Не привязана к конкретному тенанту клиента — это роль внутри
    зарезервированного спецтенанта `org_slug == "platform"` (владелец
    платформы/staff), отдельная система ролей от `TenantRolePolicy`.
    """

    _ORDER = PlatformRole.all()
    _ROLE_ENUM = PlatformRole

    def has_role(self, ctx: TenantContext, minimum: PlatformRole) -> bool:
        """
        Проверяет, что ctx — платформенный актор с ролью не ниже minimum.

        Возвращает `False`, если ctx — обычный тенант (не `platform`), либо
        среди его ролей нет ни одной распознанной платформенной, достаточной
        по иерархии.
        """
        if ctx.org_slug != 'platform':
            return False
        return self.meets_minimum_in(ctx.roles, 'platform:', minimum)


class TenantRolePolicy(RoleHierarchyPolicy[TenantRole]):
    """Иерархия ролей доступа к ресурсам тенанта (viewer < operator < admin)."""

    _ORDER = TenantRole.all()
    _ROLE_ENUM = TenantRole

    def has_membership_role(self, ctx: TenantContext, slug: str, minimum: TenantRole) -> bool:
        """
        Проверяет, что у ctx в тенанте `slug` по прямому членству роль не ниже minimum.

        Это постоянная принадлежность к команде тенанта, в отличие от
        разового доступа через grant (см. `has_grant_role`).
        """
        return self.meets_minimum_in(ctx.roles, f'{slug}:', minimum)

    def has_grant_role(self, ctx: TenantContext, slug: str, minimum: TenantRole) -> bool:
        """
        Проверяет, что у ctx в тенанте `slug` по cross-tenant grant'у роль не ниже minimum.

        В отличие от `has_membership_role`, это не членство в команде тенанта,
        а разовый доступ, выданный платформенному персоналу (`platform:staff`)
        к конкретному тенанту — например, для поддержки клиента без того,
        чтобы становиться полноценным участником его команды. Хранится
        отдельно, в `ctx.grants` (не в `ctx.roles`).
        """
        return self.meets_minimum_in(ctx.grants, f'{slug}:', minimum)
