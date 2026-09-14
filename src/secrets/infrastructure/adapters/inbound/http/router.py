from fastapi import APIRouter

from src.secrets.infrastructure.adapters.inbound.http.delete_secret.route import (
    router as delete_secret_router,
)
from src.secrets.infrastructure.adapters.inbound.http.list_secrets.route import (
    router as list_secrets_router,
)
from src.secrets.infrastructure.adapters.inbound.http.read_secret.route import (
    router as read_secret_router,
)
from src.secrets.infrastructure.adapters.inbound.http.write_secret.route import (
    router as write_secret_router,
)

router = APIRouter(prefix='/{slug}/secrets', tags=['secrets'])

router.include_router(list_secrets_router)
router.include_router(read_secret_router)
router.include_router(write_secret_router)
router.include_router(delete_secret_router)
