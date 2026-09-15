from fastapi import APIRouter

from src.tenancy.infrastructure.adapters.inbound.http.deletetenant.route import (
    router as deletetenant_router,
)
from src.tenancy.infrastructure.adapters.inbound.http.gettenant.route import (
    router as gettenant_router,
)
from src.tenancy.infrastructure.adapters.inbound.http.listtenants.route import (
    router as listtenants_router,
)
from src.tenancy.infrastructure.adapters.inbound.http.provisiontenant.route import (
    router as provisiontenant_router,
)
from src.tenancy.infrastructure.adapters.inbound.http.updatetenant.route import (
    router as updatetenant_router,
)

# В эталонной реализации (platform-backend) этот роутер — пустой стаб
# (контекст `tenancy` там мид-миграционный). Здесь агрегированы все 5
# use case'ов тенанта, mount на /api/v1/platform/tenants/... — см. старый
# README.md / docs/ARCHITECTURE.md.
router = APIRouter(prefix='/platform/tenants', tags=['tenancy'])

router.include_router(listtenants_router)
router.include_router(provisiontenant_router)
router.include_router(gettenant_router)
router.include_router(updatetenant_router)
router.include_router(deletetenant_router)
