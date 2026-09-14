from fastapi import APIRouter
from starlette import status

from src.secrets.infrastructure.adapters.inbound.http.router import (
    router as secrets_router,
)
from src.shared.auth.http.router import router as auth_router
from src.shared.web.api_settings import get_api_settings
from src.shared.web.routes.health_check import router as health_check_router
from src.shared.web.web_models import BaseWebOutputModel
from src.team.infrastructure.adapters.inbound.http.router import (
    router as team_router,
)
from src.tenancy.infrastructure.adapters.inbound.http.router import (
    router as tenancy_router,
)

api_settings = get_api_settings()
router = APIRouter(
    responses={status.HTTP_422_UNPROCESSABLE_ENTITY: {'model': BaseWebOutputModel}},
)

v1_router = APIRouter(prefix=api_settings.api_v1_prefix)
v1_router.include_router(auth_router)
v1_router.include_router(tenancy_router)
v1_router.include_router(team_router)
v1_router.include_router(secrets_router)

router.include_router(health_check_router)
router.include_router(v1_router)
