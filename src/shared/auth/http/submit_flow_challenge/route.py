from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Request

from src.shared.auth.client import AuthClient
from src.shared.auth.http.flow_challenge_presenter import FlowChallengePresenter
from src.shared.auth.http.flow_challenge_web_models import FlowChallengeWebOutputModel
from src.shared.web.web_models import BaseWebOutputModel

router = APIRouter()


@router.post('/flow/{flow_slug}/')
@inject
async def submit_flow_challenge(
    flow_slug: str,
    request: Request,
    auth_client: FromDishka[AuthClient],
    presenter: FromDishka[FlowChallengePresenter],
) -> BaseWebOutputModel[FlowChallengeWebOutputModel]:
    """Отправляет ответ пользователя на текущий challenge логин-флоу."""
    session_id = request.cookies.get('authentik_session')
    body = await request.json()
    challenge = await auth_client.submit_challenge(flow_slug, body, session_id)
    result = presenter.present(challenge)
    return result.as_web_output()
