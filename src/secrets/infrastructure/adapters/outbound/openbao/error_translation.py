"""Трансляция сырых исключений hvac/requests в типизированные `OpenBaoError`."""

import functools
from collections.abc import Callable

import hvac.exceptions
import requests.exceptions

from src.secrets.infrastructure.adapters.outbound.openbao.exceptions import (
    OpenBaoConnectionError,
    OpenBaoError,
    OpenBaoPermissionDeniedError,
    OpenBaoSecretNotFoundError,
    OpenBaoUnexpectedError,
)


def _translate_error(exc: Exception) -> OpenBaoError:
    """Переводит сырые исключения hvac/requests в наши типизированные `OpenBaoError`."""
    if isinstance(exc, hvac.exceptions.InvalidPath):
        return OpenBaoSecretNotFoundError(original_error=exc)
    if isinstance(exc, (hvac.exceptions.Forbidden, hvac.exceptions.Unauthorized)):
        return OpenBaoPermissionDeniedError(original_error=exc)
    if isinstance(
        exc,
        (
            hvac.exceptions.VaultDown,
            hvac.exceptions.VaultNotInitialized,
            hvac.exceptions.BadGateway,
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        ),
    ):
        return OpenBaoConnectionError(original_error=exc)
    return OpenBaoUnexpectedError(original_error=exc)


def translate_errors[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    """Ловит любые исключения hvac/requests из метода и поднимает вместо них `OpenBaoError`."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            raise _translate_error(exc) from exc

    return wrapper
