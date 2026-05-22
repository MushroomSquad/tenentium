import time

import httpx
from jwt.algorithms import RSAAlgorithm

from app.config import settings

_cache: dict = {"keys": {}, "fetched_at": 0.0}
_CACHE_TTL = 300


async def fetch_public_key(kid: str):
    now = time.monotonic()
    if now - _cache["fetched_at"] > _CACHE_TTL or kid not in _cache["keys"]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{settings.authentik_url}/application/o/{settings.authentik_client_id}/jwks/"
            )
            resp.raise_for_status()
            jwks = resp.json()
        _cache["keys"] = {
            key["kid"]: RSAAlgorithm.from_jwk(key)
            for key in jwks.get("keys", [])
        }
        _cache["fetched_at"] = now
    return _cache["keys"].get(kid)

