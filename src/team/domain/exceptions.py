from src.shared_kernel.exceptions import (
    DomainError,
    EntityNotFoundError,
    EntityValidationError,
    PermissionDeniedError,
)


class TeamError(DomainError):
    """Базовая ошибка домена `team`."""

    detail = 'Team error'
    ru_detail = 'Ошибка в разделе команды'


class TeamAccessDeniedError(PermissionDeniedError, TeamError):
    """Роль вызывающего недостаточна для этого действия над командой."""

    detail = 'Insufficient team role'
    ru_detail = 'Недостаточно прав для этого действия в команде'


class LastAdminError(EntityValidationError, TeamError):
    """Нельзя понизить в роли или удалить последнего админа тенанта."""

    detail = 'Cannot remove or demote the last admin'
    ru_detail = 'Нельзя удалить или понизить последнего админа'


class TeamMemberNotFound(EntityNotFoundError, TeamError):
    pass
