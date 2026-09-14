from src.shared.web.web_models import BaseResponseDataModel
from src.shared_kernel.value_object import TenantRole


class TeamMemberWebOutputModel(BaseResponseDataModel):
    id: str
    username: str
    email: str
    name: str
    is_active: bool
    role: TenantRole
