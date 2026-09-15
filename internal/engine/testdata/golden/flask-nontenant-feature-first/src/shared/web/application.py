from dishka import make_container
from dishka.integrations.flask import setup_dishka
from flask import Flask

from src.shared.di.providers import get_providers_list
from src.shared.web.routes.blueprints import register_blueprints


def create_app() -> Flask:
    app = Flask(__name__)
    container = make_container(*get_providers_list())
    setup_dishka(container=container, app=app)
    register_blueprints(app)
    return app
