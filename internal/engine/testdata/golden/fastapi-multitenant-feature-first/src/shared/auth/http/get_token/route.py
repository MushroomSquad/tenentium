from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Form

from src.shared.auth.client import AuthClient
from src.shared.auth.exceptions import InvalidCredentialsError
from src.shared.auth.http.token_presenter import TokenPresenter
from src.shared.auth.http.token_web_models import TokenWebOutputModel
from src.shared.web.web_models import BaseWebOutputModel

router = APIRouter()


@router.post('/token/')
@inject
async def get_token(
    auth_client: FromDishka[AuthClient],
    presenter: FromDishka[TokenPresenter],
    username: str = Form(...),
    password: str = Form(...),
) -> BaseWebOutputModel[TokenWebOutputModel]:
    """
    Обменивает username+password на JWT через Authentik ROPC.

    Authentik 2024.12 не принимает обычный пароль пользователя в ROPC —
    сначала проверяем его через flow executor, затем меняем на app-password
    токен пользователя и уже его обмениваем на JWT.
    """
    user = await auth_client.verify_user_password(username, password)
    if user is None:
        raise InvalidCredentialsError

    identifier = f'platform-api-{user["pk"]}'
    app_password = await auth_client.get_or_create_app_password(user['pk'], identifier)

    token_response = await auth_client.exchange_password(username, app_password)
    result = presenter.present(token_response)
    return result.as_web_output()
