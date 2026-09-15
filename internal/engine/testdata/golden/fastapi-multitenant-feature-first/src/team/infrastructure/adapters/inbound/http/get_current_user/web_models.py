from src.shared.web.web_models import BaseResponseDataModel


class CurrentUserWebOutputModel(BaseResponseDataModel):
    sub: str
    org_slug: str
    roles: list[str]
    grants: list[str]
