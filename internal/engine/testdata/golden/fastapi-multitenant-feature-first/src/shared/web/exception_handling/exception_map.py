from starlette import status

from src.shared_kernel.exceptions import (
    EntityAlreadyExistError,
    EntityNotFoundError,
    EntityValidationError,
    PermissionDeniedError,
)

from src.shared.db.exceptions import DatabaseError

from src.shared.auth.exceptions import AuthError
from src.shared.authentik.exceptions import AuthentikUnavailableError

from src.secrets.infrastructure.adapters.outbound.openbao.exceptions import (
    OpenBaoError,
    OpenBaoPermissionDeniedError,
    OpenBaoSecretNotFoundError,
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

    AuthError: status.HTTP_401_UNAUTHORIZED,
    AuthentikUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,

    OpenBaoError: status.HTTP_503_SERVICE_UNAVAILABLE,
    OpenBaoSecretNotFoundError: status.HTTP_404_NOT_FOUND,
    OpenBaoPermissionDeniedError: status.HTTP_403_FORBIDDEN,

}
