from src.shared_kernel.exceptions import (
    DomainError,
    EntityAlreadyExistError,
    EntityNotFoundError,
    PermissionDeniedError,
)


class TenancyError(DomainError):
    """Базовая ошибка домена `tenancy`."""

    detail = 'Tenancy error'
    ru_detail = 'Ошибка в разделе тенантов'


class TenancyAccessDeniedError(PermissionDeniedError, TenancyError):
    """Роль вызывающего недостаточна для этого действия над тенантами."""

    detail = 'Insufficient platform role'
    ru_detail = 'Недостаточно прав для управления тенантами'


class TenantNotFoundError(EntityNotFoundError, TenancyError):
    """Тенант с указанным org_slug не найден."""

    detail = 'Tenant not found'
    ru_detail = 'Тенант не найден'


class TenantAlreadyExistsError(EntityAlreadyExistError, TenancyError):
    """Тенант с таким org_slug уже существует."""

    detail = 'Tenant already exists'
    ru_detail = 'Тенант с таким slug уже существует'


class CannotDeletePlatformTenantError(TenancyError):
    """Нельзя удалить зарезервированный тенант платформы."""

    detail = 'Cannot delete the platform tenant'
    ru_detail = 'Нельзя удалить платформенный тенант'
