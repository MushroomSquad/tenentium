from src.shared.web.web_models import BaseResponseDataModel


class SecretWebOutputModel(BaseResponseDataModel):
    path: str
    data: dict[str, str]
