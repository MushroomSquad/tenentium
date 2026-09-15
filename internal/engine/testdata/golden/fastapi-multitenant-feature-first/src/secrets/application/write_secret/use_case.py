from src.secrets.application.write_secret.dto import WriteSecretInputDTO, WriteSecretOutputDTO
from src.secrets.domain.ports.secrets_policies import ISecretsPoliciesPort
from src.secrets.domain.ports.secrets_vault import ISecretsVaultPort
from src.secrets.domain.secret_path import scoped_secret_path


class WriteSecretUseCase:
    def __init__(
        self,
        secrets_vault: ISecretsVaultPort,
        secrets_policies: ISecretsPoliciesPort,
    ) -> None:
        self._secrets_vault = secrets_vault
        self._secrets_policies = secrets_policies

    def execute(self, input_dto: WriteSecretInputDTO) -> WriteSecretOutputDTO:
        """Записывает секрет по пути."""
        self._secrets_policies.can_manage_secrets(input_dto.tenant_context, input_dto.org_slug)

        path = scoped_secret_path(input_dto.org_slug, input_dto.path)
        self._secrets_vault.write_secret(path, input_dto.data)
        return WriteSecretOutputDTO(path=input_dto.path, data=input_dto.data)
