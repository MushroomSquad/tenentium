from dishka import make_container
from dishka.integrations.litestar import setup_dishka
from litestar import Litestar

from src.shared.di.providers import get_providers_list
from src.shared.web.routes.routes import route_handlers


def create_app() -> Litestar:
    app = Litestar(route_handlers=route_handlers)
    container = make_container(*get_providers_list())
    setup_dishka(container=container, app=app)
    return app
