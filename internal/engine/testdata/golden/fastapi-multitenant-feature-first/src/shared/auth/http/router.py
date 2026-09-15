from fastapi import APIRouter

from src.shared.auth.http.get_flow_challenge.route import (
    router as get_flow_challenge_router,
)
from src.shared.auth.http.get_token.route import router as get_token_router
from src.shared.auth.http.refresh_token.route import router as refresh_token_router
from src.shared.auth.http.submit_flow_challenge.route import (
    router as submit_flow_challenge_router,
)

router = APIRouter(prefix='/auth', tags=['auth'])

router.include_router(get_token_router)
router.include_router(refresh_token_router)
router.include_router(get_flow_challenge_router)
router.include_router(submit_flow_challenge_router)
