"""
Мапа доменных и инфраструктурных исключений на HTTP статус-коды.

Используется exception-handler'ом FastAPI, чтобы по типу пойманного
исключения выбрать корректный статус ответа, не размазывая эту логику
по роутерам bounded contexts.

Структура:
    CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES — базовые доменные ошибки из
        `shared_kernel.exceptions`, общие для всех bounded contexts
        (не найдено / уже существует / ошибка валидации / нет прав).
        Starlette ищет handler по MRO исключения — поэтому регистрации
        одной из этих 4 базовых ошибок достаточно, чтобы автоматически
        замаппился и любой её наследник в конкретном контексте (например,
        `team.domain.exceptions.TeamMemberNotFound(EntityNotFoundError, TeamError)`)
        без отдельной записи здесь.
    LOGICAL_EXCEPTIONS_TO_STATUS_CODES — специфичные для конкретных
        bounded contexts доменные ошибки (наследники `DomainError`, не
        сводимые к базовой CRUD-семантике сущности — то есть НЕ наследующие
        ни один из 4 классов выше). Пополняется по мере появления таких
        исключений в контекстах — пример: `CannotDeletePlatformTenantError`
        наследует только `TenancyError`, а не `PermissionDeniedError` и
        подобные, поэтому нуждается в отдельной записи.
    DOMAIN_EXCEPTIONS_TO_STATUS_CODES — объединение двух мап выше; именно
        она используется handler'ом.
    INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES — ошибки инфраструктурного
        слоя (БД, внешние сервисы), см. `shared.exceptions.InfrastructureError`.
"""

from starlette import status

from src.secrets.infrastructure.adapters.outbound.openbao.exceptions import (
    OpenBaoError,
    OpenBaoPermissionDeniedError,
    OpenBaoSecretNotFoundError,
)
from src.shared.auth.exceptions import AuthError
from src.shared.authentik.exceptions import AuthentikUnavailableError
from src.shared.db.exceptions import DatabaseError
from src.shared_kernel.exceptions import (
    EntityAlreadyExistError,
    EntityNotFoundError,
    EntityValidationError,
    PermissionDeniedError,
)
from src.tenancy.domain.exceptions import CannotDeletePlatformTenantError

CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    EntityNotFoundError: status.HTTP_404_NOT_FOUND,
    EntityAlreadyExistError: status.HTTP_409_CONFLICT,
    EntityValidationError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
}

LOGICAL_EXCEPTIONS_TO_STATUS_CODES = {
    CannotDeletePlatformTenantError: status.HTTP_403_FORBIDDEN,
}

DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    **CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES,
    **LOGICAL_EXCEPTIONS_TO_STATUS_CODES,
}

INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES = {
    DatabaseError: status.HTTP_503_SERVICE_UNAVAILABLE,
    OpenBaoError: status.HTTP_503_SERVICE_UNAVAILABLE,
    OpenBaoSecretNotFoundError: status.HTTP_404_NOT_FOUND,
    OpenBaoPermissionDeniedError: status.HTTP_403_FORBIDDEN,
    AuthError: status.HTTP_401_UNAUTHORIZED,
    AuthentikUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}
