import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.engine import init_db
from app.routers import auth, me, platform, secrets, users

logger = logging.getLogger(__name__)


async def _provision_tenant_zero() -> None:
    from app.core.provisioning import TenantProvisioner

    provisioner = TenantProvisioner()
    for attempt in range(10):
        try:
            await provisioner.provision("platform", "Platform Admin", plan="internal")
            logger.info("Tenant Zero provisioned")
            return
        except Exception as exc:
            wait = min(2**attempt, 60)
            logger.warning("Tenant Zero provisioning failed: %s; retrying in %ss", exc, wait)
            await asyncio.sleep(wait)
    logger.error("Tenant Zero provisioning failed after retries")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    asyncio.create_task(_provision_tenant_zero())
    yield


app = FastAPI(title="Multitenant Core API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(platform.router)
app.include_router(users.router)
app.include_router(secrets.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}

