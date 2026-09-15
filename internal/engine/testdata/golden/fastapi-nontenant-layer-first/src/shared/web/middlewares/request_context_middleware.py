"""Middleware для трассировки запросов и структурированного логирования их входа/выхода."""

import json
import logging
import time
import uuid
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from src.shared.logging import logging_context

logger = logging.getLogger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Присваивает каждому запросу `trace_id` и логирует сводки входа/выхода.

    На входе (`request_summary_input`) логируются метод, путь, IP клиента,
    User-Agent, Referer и тело запроса (если JSON). На выходе
    (`request_summary_output`) — статус, длительность обработки и тело
    ответа. Чувствительные поля (`password`, `token`, `authorization` и
    т.п. — см. `_SENSITIVE_FIELDS`) в логируемых payload'ах маскируются.

    `trace_id` кладётся в `logging_context` (чтобы все логи в рамках
    запроса были помечены одним значением) и возвращается клиенту в
    заголовке ответа (`x-request-id` по умолчанию) для сквозной трассировки.

    Точка расширения: интеграция с Sentry (или аналогом) естественно
    встраивается здесь же — прикрепить `trace_id` к текущему scope перед
    обработкой запроса. В этом шаблоне такой зависимости нет, поэтому
    интеграция не подключена.
    """

    _SENSITIVE_FIELDS: set[str] = {
        'password',
        'token',
        'authorization',
        'secret',
        'refresh_token',
    }

    def __init__(self, app, header_name: str = 'x-request-id') -> None:
        super().__init__(app)
        self.header_name = header_name

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Оборачивает запрос: генерирует trace_id, логирует вход/выход, пробрасывает исполнение дальше."""
        if request.url.path == '/metrics':
            return await call_next(request)

        start = time.perf_counter()
        trace_id = uuid.uuid4().hex
        logging_context.set_trace_id(trace_id)

        body_bytes = await request.body()
        logger.info(
            'request_summary_input',
            extra={
                'method': request.method,
                'path': request.url.path,
                'client_ip': self._get_client_ip(request),
                'user_agent': request.headers.get('user-agent'),
                'referer': request.headers.get('referer'),
                'payload': self._parse_and_sanitize(
                    body_bytes,
                    request.headers.get('content-type', ''),
                    {'path': request.url.path},
                ),
            },
        )

        response = await call_next(request)

        response_body = b''
        async for chunk in response.body_iterator:
            response_body += chunk

        response = Response(
            content=response_body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )

        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.info(
            'request_summary_output',
            extra={
                'method': request.method,
                'path': request.url.path,
                'status': response.status_code,
                'duration_ms': duration_ms,
                'user_id': getattr(request.state, 'user_id', logging_context.get_user_id()),
                'payload': self._parse_and_sanitize(
                    response_body,
                    response.headers.get('content-type', ''),
                    {'path': request.url.path, 'status': response.status_code},
                ),
            },
        )

        response.headers.setdefault(self.header_name, trace_id)
        return response

    @classmethod
    def _sanitize_payload(cls, data: Any) -> Any:
        """Рекурсивно маскирует значения чувствительных полей (`_SENSITIVE_FIELDS`) в payload'е."""
        if isinstance(data, dict):
            sanitized: dict[Any, Any] = {}
            for key, value in data.items():
                if isinstance(key, str) and key.lower() in cls._SENSITIVE_FIELDS:
                    sanitized[key] = '***'
                else:
                    sanitized[key] = cls._sanitize_payload(value)
            return sanitized
        if isinstance(data, list):
            return [cls._sanitize_payload(item) for item in data]
        return data

    @classmethod
    def _parse_and_sanitize(
        self, body_bytes: bytes, content_type: str, log_extra: dict,
    ) -> Any | None:
        """
        Парсит тело запроса/ответа как JSON и маскирует чувствительные поля.

        Возвращает None, если тело пустое, не JSON, либо не распарсилось —
        в последнем случае ошибка разбора логируется отдельно, чтобы не
        терять сигнал о повреждённом payload'е.
        """
        if not body_bytes or 'application/json' not in content_type:
            return None

        try:
            raw_json = json.loads(body_bytes)
            return self._sanitize_payload(raw_json)
        except (json.JSONDecodeError, RecursionError, TypeError, MemoryError) as exc:
            logger.error(
                'failed_to_prepare_payload_for_logging',
                extra=log_extra,
                exc_info=exc,
            )
            return None

    def _get_client_ip(self, request: Request) -> str | None:
        """Определяет реальный IP клиента с учётом заголовков прокси (X-Forwarded-For, X-Real-IP)."""
        forwarded_for = request.headers.get('x-forwarded-for')
        if forwarded_for:
            return forwarded_for.split(',')[0].strip()

        real_ip = request.headers.get('x-real-ip')
        if real_ip:
            return real_ip.strip()

        return request.client.host if request.client else None
