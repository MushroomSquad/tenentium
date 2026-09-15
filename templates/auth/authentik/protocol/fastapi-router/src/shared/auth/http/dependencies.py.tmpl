"""Верификация JWT входящего запроса и извлечение identity-контекста."""

from typing import Annotated

import jwt as pyjwt
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.shared.auth.client import AuthClient
from src.shared.auth.exceptions import (
    InvalidTokenError,
    MissingOrgClaimError,
    MissingTokenError,
    TokenExpiredError,
    UnknownSigningKeyError,
)
from src.shared_kernel.value_object import TenantContext

security = HTTPBearer(auto_error=False)


class RequestAuthenticator:
    """Верифицирует JWT и строит identity-контекст вызывающего (`TenantContext`)."""

    def __init__(self, auth_client: AuthClient) -> None:
        self._auth_client = auth_client

    async def authenticate(self, token: str) -> TenantContext:
        try:
            header = pyjwt.get_unverified_header(token)
        except pyjwt.DecodeError:
            raise InvalidTokenError

        public_key = await self._auth_client.get_public_key(header.get('kid', ''))
        if not public_key:
            raise UnknownSigningKeyError

        try:
            payload = pyjwt.decode(
                token,
                public_key,
                algorithms=['RS256'],
                options={'verify_aud': False},
            )
        except pyjwt.ExpiredSignatureError:
            raise TokenExpiredError
        except pyjwt.PyJWTError:
            raise InvalidTokenError

        org_slug = payload.get('org', '')
        if not org_slug:
            raise MissingOrgClaimError

        return TenantContext(
            sub=payload['sub'],
            org_slug=org_slug,
            roles=payload.get('roles', []),
            grants=payload.get('grants', []),
        )


@inject
async def authenticate_request(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    authenticator: FromDishka[RequestAuthenticator],
) -> TenantContext:
    """FastAPI-зависимость: достаёт bearer-токен и делегирует верификацию `RequestAuthenticator`."""
    if not credentials:
        raise MissingTokenError
    return await authenticator.authenticate(credentials.credentials)
