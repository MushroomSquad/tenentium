from src.secrets.application.write_secret.dto import WriteSecretOutputDTO
from src.secrets.infrastructure.adapters.inbound.http.write_secret.web_models import (
    SecretWebOutputModel,
)


class WriteSecretPresenter:
    def present(self, output_dto: WriteSecretOutputDTO) -> SecretWebOutputModel:
        return SecretWebOutputModel(path=output_dto.path, data=output_dto.data)
