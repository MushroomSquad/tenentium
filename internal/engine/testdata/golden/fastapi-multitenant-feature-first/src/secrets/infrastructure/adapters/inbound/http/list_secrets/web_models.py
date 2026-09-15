from src.shared.web.web_models import BaseResponseDataModel


class SecretKeysWebOutputModel(BaseResponseDataModel):
    keys: list[str]
