from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Request

from src.shared.auth.client import AuthClient
from src.shared.auth.http.flow_challenge_presenter import FlowChallengePresenter
from src.shared.auth.http.flow_challenge_web_models import FlowChallengeWebOutputModel
from src.shared.web.web_models import BaseWebOutputModel

router = APIRouter()


@router.get('/flow/{flow_slug}/')
@inject
async def get_flow_challenge(
    flow_slug: str,
    request: Request,
    auth_client: FromDishka[AuthClient],
    presenter: FromDishka[FlowChallengePresenter],
) -> BaseWebOutputModel[FlowChallengeWebOutputModel]:
    """Текущий challenge шага логин-флоу."""
    session_id = request.cookies.get('authentik_session')
    challenge = await auth_client.get_challenge(flow_slug, session_id)
    result = presenter.present(challenge)
    return result.as_web_output()
