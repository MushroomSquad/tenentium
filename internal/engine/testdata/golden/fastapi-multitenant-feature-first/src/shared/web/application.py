import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI

from sqlalchemy.ext.asyncio import AsyncEngine

from starlette.middleware.cors import CORSMiddleware


from src.shared.db.init_db import init_models

from src.shared.di.app_root_provider import application_root_provider
from src.shared.web.api_settings import APISettings

import asyncio

from src.shared.web.bootstrap import provision_tenant_zero

from src.shared.web.exception_handling.exception_handling import setup_exception_handlers
from src.shared.web.middlewares.cors_middleware import get_cors_middleware_kwargs
from src.shared.web.middlewares.request_context_middleware import RequestContextMiddleware
from src.shared.web.routes.router import router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Старт приложения: создаёт таблицы БД (см. `init_db.py` про выбор без
    Alembic) и запускает провижининг Tenant Zero (`platform`) фоновой
    задачей — не блокирует приём запросов, но гарантирует, что бутстрап
    идёт с ретраями, пока зависимости (Authentik/OpenBao/PostgreSQL) ещё
    поднимаются.
    """
    engine = await application_root_provider.get(AsyncEngine)
    await init_models(engine)
    asyncio.create_task(provision_tenant_zero())
    yield


class Application:
    """
    Фабрика FastAPI-приложения.

    Собирает инстанс `FastAPI` из `APISettings`: подключает DI-контейнер
    (dishka), middleware, общий роутер со всеми bounded contexts и
    exception-handler'ы. Также умеет запускать приложение через uvicorn
    (`run`) — используется как единая точка входа для локального запуска.
    """

    def __init__(self, settings: APISettings) -> None:
        self._settings = settings

    def _add_middlewares(self, application: FastAPI) -> None:
        """Подключает middleware к приложению"""
        application.add_middleware(
            CORSMiddleware,
            **get_cors_middleware_kwargs(self._settings),
        )
        application.add_middleware(RequestContextMiddleware)

    def _create_application(self) -> FastAPI:
        """Создаёт и полностью настраивает инстанс FastAPI, готовый к запуску."""
        application = FastAPI(
            title=self._settings.title,
            version=self._settings.version,
            docs_url=self._settings.docs_url,
            redoc_url=self._settings.redoc_url,
            openapi_url=self._settings.openapi_url,
            lifespan=_lifespan,
        )
        setup_dishka(app=application, container=application_root_provider)
        self._add_middlewares(application)
        application.include_router(router)
        setup_exception_handlers(application)
        return application

    def run(self):
        """Создаёт приложение и запускает его через uvicorn на host/port из настроек."""
        application = self._create_application()
        logger.info(
            'application_starting',
            extra={
                'host': self._settings.host,
                'port': self._settings.port,
                'environment': self._settings.environment,
            },
        )
        uvicorn.run(
            app=application,
            host=self._settings.host,
            port=self._settings.port,
            log_level=logging.WARNING,
        )
