import logging
from logging import config

from src.shared.logging.logging_settings import get_logging_config
from src.shared.web.api_settings import get_api_settings
from src.shared.web.application import Application

if __name__ == '__main__':
    logging.config.dictConfig(get_logging_config())
    api_settings = get_api_settings()
    application = Application(settings=api_settings)
    application.run()
