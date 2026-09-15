from datetime import datetime

from pydantic import Field

from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.updatetenant.dto import UpdateTenantInputDTO


class UpdateTenantWebInputModel(BaseWebInputModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=255)
    plan: str | None = Field(default=None, pattern='^(starter|pro|enterprise|internal)$')
    status: str | None = Field(default=None, pattern='^(active|suspended)$')

    def as_dto(self, org_slug: str, tenant_context: TenantContext) -> UpdateTenantInputDTO:
        return UpdateTenantInputDTO(
            org_slug=org_slug,
            tenant_context=tenant_context,
            display_name=self.display_name,
            plan=self.plan,
            status=self.status,
        )


class TenantWebOutputModel(BaseResponseDataModel):
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime
