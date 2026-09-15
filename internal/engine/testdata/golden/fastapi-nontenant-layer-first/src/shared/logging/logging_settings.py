"""Конфигурация структурированного JSON-логирования для `logging.config.dictConfig`."""

import json
import logging
from datetime import datetime, timezone

from src.shared.logging import logging_context
from src.shared.web.api_settings import get_api_settings

api_settings = get_api_settings()


class JsonFormatter(logging.Formatter):
    """
    Форматтер логов, превращающий каждую запись в одну JSON-строку.

    Помимо стандартных полей (`timestamp`, `level`, `logger`, `message`,
    `environment`, место в коде) добавляет корреляционные идентификаторы
    (`trace_id`, `user_id` — см. `_add_correlation_ids`) и опциональные поля
    из `OPTIONAL_FIELDS` (см. `_add_optional_fields`), если они присутствуют
    в записи лога через `extra`. Такой формат удобно парсить системами
    агрегации логов (ELK, Loki и т.п.) без regex-разбора текста.
    """

    OPTIONAL_FIELDS: tuple[str, ...] = (
        'method',
        'path',
        'status',
        'duration_ms',
        'client_ip',
        'user_agent',
        'referer',
        'error_type',
        'error_message',
        'error_traceback',
        'payload',
    )

    def format(self, record: logging.LogRecord) -> str:
        """Собирает запись лога в JSON-строку: базовые поля + корреляционные id + опциональные поля."""
        payload = self._create_base_payload(record)
        self._add_correlation_ids(payload, record)
        self._add_optional_fields(payload, record)
        return json.dumps(payload, ensure_ascii=False)

    def _create_base_payload(self, record: logging.LogRecord) -> dict[str, str]:
        """Формирует обязательные поля, присутствующие в каждой записи лога."""
        return {
            'timestamp': datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'environment': getattr(record, 'environment', api_settings.environment),
            'filename': record.filename,
            'lineno': record.lineno,
            'funcName': record.funcName,
        }

    def _add_correlation_ids(self, payload: dict[str, str], record: logging.LogRecord) -> None:
        """
        Добавляет идентификаторы, по которым можно связать разные записи лога,
        относящиеся к одному запросу (`trace_id`), пользователю (`user_id`) и,
        при необходимости, к бизнес-операции (order_id, payment_id и т.п.).
        """

        payload['trace_id'] = getattr(record, 'trace_id', logging_context.get_trace_id())
        payload['user_id'] = getattr(record, 'user_id', logging_context.get_user_id())

    def _add_optional_fields(self, payload: dict[str, str], record: logging.LogRecord) -> None:
        """
        Добавляет разрешённые опциональные поля из записи лога (path, status,
        duration_ms, client_ip, детали ошибки и т.п.), если они присутствуют —
        чтобы они попадали в JSON-лог, но не раздували каждую запись без нужды.
        """
        for key in self.OPTIONAL_FIELDS:
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val


def get_logging_config() -> dict:
    """Возвращает конфиг для `logging.config.dictConfig`: JSON-форматтер + вывод в stdout."""
    level = 'DEBUG' if api_settings.debug else 'INFO'
    return {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'json': {
                '()': JsonFormatter,
            },
        },
        'handlers': {
            'console': {
                'class': 'logging.StreamHandler',
                'formatter': 'json',
                'level': level,
            },
        },
        'root': {
            'level': level,
            'handlers': ['console'],
        },
        'loggers': {
            # access-лог uvicorn дублирует то, что уже пишет
            # RequestContextMiddleware в структурированном JSON-виде.
            'uvicorn.access': {
                'level': 'WARNING',
                'handlers': ['console'],
                'propagate': False,
            },
        },
    }
