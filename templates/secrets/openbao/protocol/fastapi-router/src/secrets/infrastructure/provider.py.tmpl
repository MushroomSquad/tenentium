from dishka import Provider, Scope, provide, provide_all

from src.secrets.application.delete_secret.use_case import DeleteSecretUseCase
from src.secrets.application.list_secrets.use_case import ListSecretsUseCase
from src.secrets.application.read_secret.use_case import ReadSecretUseCase
from src.secrets.application.write_secret.use_case import WriteSecretUseCase
from src.secrets.domain.policies import SecretsPolicies
from src.secrets.domain.ports.secrets_policies import ISecretsPoliciesPort
from src.secrets.infrastructure.adapters.inbound.http.list_secrets.presenter import (
    ListSecretsPresenter,
)
from src.secrets.infrastructure.adapters.inbound.http.read_secret.presenter import (
    ReadSecretPresenter,
)
from src.secrets.infrastructure.adapters.inbound.http.write_secret.presenter import (
    WriteSecretPresenter,
)


class SecretProvider(Provider):
    scope = Scope.REQUEST

    policies = provide(SecretsPolicies, provides=ISecretsPoliciesPort)

    use_cases = provide_all(
        ListSecretsUseCase,
        ReadSecretUseCase,
        WriteSecretUseCase,
        DeleteSecretUseCase,
    )

    presenters = provide_all(
        ListSecretsPresenter,
        ReadSecretPresenter,
        WriteSecretPresenter,
    )
