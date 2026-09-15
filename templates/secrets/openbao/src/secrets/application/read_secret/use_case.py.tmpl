from src.secrets.application.read_secret.dto import ReadSecretInputDTO, ReadSecretOutputDTO
from src.secrets.domain.exceptions import SecretNotFoundError
from src.secrets.domain.ports.secrets_policies import ISecretsPoliciesPort
from src.secrets.domain.ports.secrets_vault import ISecretsVaultPort
from src.secrets.domain.secret_path import scoped_secret_path


class ReadSecretUseCase:
    def __init__(
        self,
        secrets_vault: ISecretsVaultPort,
        secrets_policies: ISecretsPoliciesPort,
    ) -> None:
        self._secrets_vault = secrets_vault
        self._secrets_policies = secrets_policies

    def execute(self, input_dto: ReadSecretInputDTO) -> ReadSecretOutputDTO:
        """Читает секрет по пути. Бросает `SecretNotFoundError`, если секрета нет."""
        self._secrets_policies.can_view_secrets(input_dto.tenant_context, input_dto.org_slug)

        data = self._secrets_vault.read_secret(
            scoped_secret_path(input_dto.org_slug, input_dto.path)
        )
        if data is None:
            raise SecretNotFoundError
        return ReadSecretOutputDTO(path=input_dto.path, data=data)
