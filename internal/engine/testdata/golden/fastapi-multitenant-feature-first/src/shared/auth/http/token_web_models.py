from src.shared.web.web_models import BaseResponseDataModel


class TokenWebOutputModel(BaseResponseDataModel):
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: str | None = None
