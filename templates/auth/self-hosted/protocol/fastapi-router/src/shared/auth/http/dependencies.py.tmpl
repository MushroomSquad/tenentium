from typing import Annotated

import jwt
from fastapi import Header, HTTPException, status

from src.shared.auth.self_hosted_context import SelfHostedAuthContext
from src.shared.auth.self_hosted_settings import get_self_hosted_auth_settings


def authenticate_request(authorization: Annotated[str, Header()]) -> SelfHostedAuthContext:
    settings = get_self_hosted_auth_settings()
    if not authorization.startswith('Bearer '):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Missing bearer token')
    token = authorization.removeprefix('Bearer ')
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=['HS256'])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token') from exc
    return SelfHostedAuthContext(
        sub=claims['sub'], org_slug=claims.get('org', ''),
        roles=claims.get('roles', []), grants=claims.get('grants', []),
    )
