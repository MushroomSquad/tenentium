from dishka import make_async_container

from src.shared.di.providers import get_providers_list

application_root_provider = make_async_container(*get_providers_list())
