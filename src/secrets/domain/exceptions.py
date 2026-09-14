from src.shared_kernel.exceptions import DomainError, EntityNotFoundError, PermissionDeniedError


class SecretsError(DomainError):
    """Базовая ошибка домена `secrets`."""

    detail = 'Secrets error'
    ru_detail = 'Ошибка в разделе секретов'


class SecretNotFoundError(EntityNotFoundError, SecretsError):
    """Секрет не найден по указанному пути (не существует или уже был удалён)."""

    detail = 'Secret not found'
    ru_detail = 'Секрет не найден'


class SecretsAccessDeniedError(PermissionDeniedError, SecretsError):
    """Роль вызывающего недостаточна для этого действия с секретами тенанта."""

    detail = 'Insufficient role for secrets'
    ru_detail = 'Недостаточно прав для этого действия с секретами'
