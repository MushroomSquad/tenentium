import hvac
from dishka import Provider, Scope, provide

from src.secrets.domain.ports.secrets_vault import ISecretsVaultPort
from src.secrets.infrastructure.adapters.outbound.openbao.openbao_client import OpenBaoClient
from src.secrets.infrastructure.adapters.outbound.openbao.openbao_settings import (
    OpenBaoSettings,
    get_openbao_settings,
)


class OpenBAOProvider(Provider):
    scope = Scope.APP

    @provide
    def get_openbao_settings(self) -> OpenBaoSettings:
        return get_openbao_settings()

    @provide
    def get_hvac_client(self, settings: OpenBaoSettings) -> hvac.Client:
        return hvac.Client(url=settings.addr, token=settings.token)

    @provide
    def get_secrets_vault(self, client: hvac.Client) -> ISecretsVaultPort:
        return OpenBaoClient(client=client)
