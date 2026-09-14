from datetime import datetime

from src.shared.web.web_models import BaseResponseDataModel


class TenantWebOutputModel(BaseResponseDataModel):
    org_slug: str
    display_name: str
    plan: str
    status: str
    created_at: datetime
