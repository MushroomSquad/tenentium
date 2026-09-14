from src.secrets.application.write_secret.dto import WriteSecretInputDTO
from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext


class SecretWriteWebInputModel(BaseWebInputModel):
    data: dict[str, str]

    def as_dto(
        self, org_slug: str, path: str, tenant_context: TenantContext
    ) -> WriteSecretInputDTO:
        return WriteSecretInputDTO(
            org_slug=org_slug,
            path=path,
            data=self.data,
            tenant_context=tenant_context,
        )


class SecretWebOutputModel(BaseResponseDataModel):
    path: str
    data: dict[str, str]
