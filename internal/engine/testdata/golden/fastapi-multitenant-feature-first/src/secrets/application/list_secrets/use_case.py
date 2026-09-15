from src.secrets.application.list_secrets.dto import ListSecretsInputDTO, ListSecretsOutputDTO
from src.secrets.domain.ports.secrets_policies import ISecretsPoliciesPort
from src.secrets.domain.ports.secrets_vault import ISecretsVaultPort
from src.secrets.domain.secret_path import scoped_secret_path


class ListSecretsUseCase:
    def __init__(
        self,
        secrets_vault: ISecretsVaultPort,
        secrets_policies: ISecretsPoliciesPort,
    ) -> None:
        self._secrets_vault = secrets_vault
        self._secrets_policies = secrets_policies

    def execute(self, input_dto: ListSecretsInputDTO) -> ListSecretsOutputDTO:
        """Список ключей секретов/подпапок по пути в неймспейсе тенанта."""
        self._secrets_policies.can_view_secrets(input_dto.tenant_context, input_dto.org_slug)

        keys = self._secrets_vault.list_path(scoped_secret_path(input_dto.org_slug, input_dto.path))
        return ListSecretsOutputDTO(keys=keys)
