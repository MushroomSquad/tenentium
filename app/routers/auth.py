import httpx
from fastapi import APIRouter, Form, HTTPException

from app.config import settings
from app.services.authentik import AuthentikAdminClient

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/token/")
async def get_token(
    username: str = Form(...),
    password: str = Form(...),
):
    client = AuthentikAdminClient()
    user = await client.verify_user_password(username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    identifier = f"platform-api-{user['pk']}"
    app_password = await client.get_or_create_app_password(user["pk"], identifier)
    async with httpx.AsyncClient(timeout=30.0) as http:
        response = await http.post(
            f"{settings.authentik_url}/application/o/token/",
            data={
                "grant_type": "password",
                "username": username,
                "password": app_password,
                "client_id": settings.authentik_client_id,
                "client_secret": settings.authentik_client_secret,
                "scope": "openid platform",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Token exchange failed")
    return response.json()


@router.post("/refresh/")
async def refresh_token(refresh_token: str = Form(...)):
    async with httpx.AsyncClient(timeout=30.0) as http:
        response = await http.post(
            f"{settings.authentik_url}/application/o/token/",
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": settings.authentik_client_id,
                "client_secret": settings.authentik_client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Refresh token invalid or expired")
    return response.json()

