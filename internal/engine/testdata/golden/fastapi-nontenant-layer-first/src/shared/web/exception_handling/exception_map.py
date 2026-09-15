from starlette import status

from src.shared_kernel.exceptions import (
    EntityAlreadyExistError,
    EntityNotFoundError,
    EntityValidationError,
    PermissionDeniedError,
)

from src.shared.db.exceptions import DatabaseError


CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    EntityNotFoundError: status.HTTP_404_NOT_FOUND,
    EntityAlreadyExistError: status.HTTP_409_CONFLICT,
    EntityValidationError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
}

LOGICAL_EXCEPTIONS_TO_STATUS_CODES = {

}

DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    **CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES,
    **LOGICAL_EXCEPTIONS_TO_STATUS_CODES,
}

INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES = {
    DatabaseError: status.HTTP_503_SERVICE_UNAVAILABLE,

}
