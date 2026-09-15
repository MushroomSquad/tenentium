from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Form

from src.shared.auth.client import AuthClient
from src.shared.auth.http.token_presenter import TokenPresenter
from src.shared.auth.http.token_web_models import TokenWebOutputModel
from src.shared.web.web_models import BaseWebOutputModel

router = APIRouter()


@router.post('/refresh/')
@inject
async def refresh_token(
    auth_client: FromDishka[AuthClient],
    presenter: FromDishka[TokenPresenter],
    refresh_token: str = Form(...),
) -> BaseWebOutputModel[TokenWebOutputModel]:
    """Обменивает refresh_token на новый access_token через Authentik."""
    token_response = await auth_client.refresh(refresh_token)
    result = presenter.present(token_response)
    return result.as_web_output()
