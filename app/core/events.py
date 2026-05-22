from app.db.engine import SessionLocal
from app.db.models.event import Event


async def log_event(
    *,
    tenant_id: str | None,
    actor_sub: str,
    actor_org: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    meta: dict | None = None,
) -> None:
    async with SessionLocal() as session:
        session.add(
            Event(
                tenant_id=tenant_id,
                actor_sub=actor_sub,
                actor_org=actor_org,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                meta=meta or {},
            )
        )
        await session.commit()

