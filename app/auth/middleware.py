from dataclasses import dataclass, field

import jwt as pyjwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth import jwks

security = HTTPBearer(auto_error=False)


@dataclass
class TenantContext:
    sub: str
    org_slug: str
    roles: list[str]
    grants: list[str] = field(default_factory=list)


async def get_current_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> TenantContext:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")

    token = credentials.credentials
    try:
        header = pyjwt.get_unverified_header(token)
        public_key = await jwks.fetch_public_key(header.get("kid", ""))
        if not public_key:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown key")
        payload = pyjwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except pyjwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    org_slug = payload.get("org", "")
    if not org_slug:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing org claim")

    return TenantContext(
        sub=payload["sub"],
        org_slug=org_slug,
        roles=payload.get("roles", []),
        grants=payload.get("grants", []),
    )

