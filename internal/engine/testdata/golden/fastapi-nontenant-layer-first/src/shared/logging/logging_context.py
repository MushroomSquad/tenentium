import contextvars
from typing import Any

_trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar('trace_id', default=None)
_user_id_var: contextvars.ContextVar[Any] = contextvars.ContextVar('user_id', default=None)


def set_trace_id(value: str | None) -> None:
    """Stores the current request's trace_id in the context."""
    _trace_id_var.set(value)


def get_trace_id() -> str | None:
    """Returns the current request's trace_id from the context, if it was set."""
    return _trace_id_var.get()


def set_user_id(value: Any) -> None:
    """Stores the current user's identifier in the request context."""
    _user_id_var.set(value)


def get_user_id() -> Any:
    """Returns the current user's identifier from the request context, if it was set."""
    return _user_id_var.get()
