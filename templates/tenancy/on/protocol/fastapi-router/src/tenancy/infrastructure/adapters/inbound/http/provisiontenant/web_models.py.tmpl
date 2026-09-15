from datetime import datetime

from pydantic import Field

from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext
from src.tenancy.application.provisiontenant.dto import ProvisionTenantInputDTO


class ProvisionTenantWebInputModel(BaseWebInputModel):
    org_slug: str = Field(..., pattern=r'^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$')
    display_name: str = Field(..., min_length=2, max_length=255)
    plan: str = Field(default='starter', pattern='^(starter|pro|enterprise)$')

    def as_dto(self, tenant_context: TenantContext) -> ProvisionTenantInputDTO:
        return ProvisionTenantInputDTO(
            org_slug=self.org_slug,
            display_name=self.display_name,
            plan=self.plan,
            tenant_context=tenant_context,
        )


class TenantWebOutputModel(BaseResponseDataModel):
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime
