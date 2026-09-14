from src.secrets.application.list_secrets.dto import ListSecretsOutputDTO
from src.secrets.infrastructure.adapters.inbound.http.list_secrets.web_models import (
    SecretKeysWebOutputModel,
)


class ListSecretsPresenter:
    def present(self, output_dto: ListSecretsOutputDTO) -> SecretKeysWebOutputModel:
        return SecretKeysWebOutputModel(keys=output_dto.keys)
