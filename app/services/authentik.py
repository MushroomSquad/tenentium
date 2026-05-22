import httpx

from app.config import settings

_TIMEOUT = 30.0


class AuthentikAdminClient:
    """Small Authentik Admin API client for tenant bootstrap and user management."""

    def __init__(self):
        self._base = f"{settings.authentik_url}/api/v3"
        self._headers = {
            "Authorization": f"Bearer {settings.authentik_service_token}",
            "Content-Type": "application/json",
        }

    async def _get(self, path: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.get(f"{self._base}{path}", headers=self._headers, params=params)
            response.raise_for_status()
            return response.json()

    async def _post(self, path: str, body: dict) -> dict:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(f"{self._base}{path}", headers=self._headers, json=body)
            response.raise_for_status()
            return response.json() if response.content else {}

    async def _delete(self, path: str) -> None:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.delete(f"{self._base}{path}", headers=self._headers)
            response.raise_for_status()

    async def get_or_create_group(self, name: str) -> dict:
        data = await self._get("/core/groups/", params={"name": name})
        if data["results"]:
            return data["results"][0]
        return await self._post("/core/groups/", {"name": name, "is_superuser": False})

    async def delete_tenant_groups(self, slug: str) -> None:
        for role in ["admin", "operator", "viewer", "staff"]:
            data = await self._get("/core/groups/", params={"name": f"{slug}:{role}"})
            for group in data.get("results", []):
                try:
                    await self._delete(f"/core/groups/{group['pk']}/")
                except Exception:
                    pass

    async def get_user_by_username(self, username: str) -> dict | None:
        data = await self._get("/core/users/", params={"username": username})
        return data["results"][0] if data["results"] else None

    async def create_user(self, username: str, email: str, name: str) -> dict:
        return await self._post(
            "/core/users/",
            {
                "username": username,
                "email": email,
                "name": name or username,
                "is_active": True,
                "path": "users",
                "type": "internal",
            },
        )

    async def set_user_password(self, user_pk: int, password: str) -> None:
        await self._post(f"/core/users/{user_pk}/set_password/", {"password": password})

    async def add_user_to_group(self, group_pk: str, user_pk: int) -> None:
        await self._post(f"/core/groups/{group_pk}/add_user/", {"pk": user_pk})

    async def remove_user_from_group(self, group_pk: str, user_pk: int) -> None:
        await self._post(f"/core/groups/{group_pk}/remove_user/", {"pk": user_pk})

    async def get_user_role_group_pk(self, slug: str, role: str) -> str | None:
        data = await self._get("/core/groups/", params={"name": f"{slug}:{role}"})
        return data["results"][0]["pk"] if data["results"] else None

    async def list_group_members(self, group_pk: str) -> list[dict]:
        data = await self._get(f"/core/groups/{group_pk}/")
        return data.get("users_obj", [])

    async def list_tenant_users(self, slug: str) -> list[dict]:
        roles = ["admin", "staff"] if slug == "platform" else ["admin", "operator", "viewer"]
        seen: dict[int, dict] = {}
        for role in roles:
            data = await self._get("/core/groups/", params={"name": f"{slug}:{role}"})
            if not data["results"]:
                continue
            members = await self.list_group_members(data["results"][0]["pk"])
            for member in members:
                pk = member["pk"]
                seen.setdefault(
                    pk,
                    {
                        "pk": pk,
                        "username": member.get("username", ""),
                        "email": member.get("email", ""),
                        "name": member.get("name", ""),
                        "is_active": member.get("is_active", True),
                        "role": role,
                    },
                )
        return list(seen.values())

    async def verify_user_password(self, username: str, password: str) -> dict | None:
        base = self._base.removesuffix("/api/v3")
        executor_url = f"{base}/api/v3/flows/executor/{settings.authentik_flow_slug}/"
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            await client.get(executor_url, params={"query": "next=/"}, headers={"Accept": "application/json"})
            step = await client.post(executor_url, json={"uid_field": username}, headers={"Accept": "application/json"})
            if step.status_code != 200 or step.json().get("component") != "ak-stage-password":
                return None
            password_step = await client.post(
                executor_url,
                json={"password": password},
                headers={"Accept": "application/json"},
            )
            if password_step.json().get("component") == "xak-flow-redirect":
                return await self.get_user_by_username(username)
        return None

    async def get_or_create_app_password(self, user_pk: int, identifier: str) -> str:
        data = await self._get("/core/tokens/", params={"identifier": identifier, "intent": "app_password"})
        if not data["results"]:
            await self._post(
                "/core/tokens/",
                {
                    "identifier": identifier,
                    "intent": "app_password",
                    "user": user_pk,
                    "expiring": False,
                },
            )
        key_data = await self._get(f"/core/tokens/{identifier}/view_key/")
        return key_data["key"]

    async def ensure_oauth2_provider(self) -> int:
        data = await self._get("/providers/oauth2/", params={"name": "platform"})
        if data["results"]:
            return data["results"][0]["pk"]
        auth_flow = await self._flow_pk(settings.authentik_flow_slug)
        result = await self._post(
            "/providers/oauth2/",
            {
                "name": "platform",
                "client_id": settings.authentik_client_id,
                "client_secret": settings.authentik_client_secret,
                "client_type": "confidential",
                "authentication_flow": auth_flow,
                "authorization_flow": auth_flow,
                "invalidation_flow": await self._flow_pk("default-provider-invalidation-flow"),
                "signing_key": await self._signing_key_pk(),
                "access_token_validity": "hours=24",
                "refresh_token_validity": "days=30",
                "include_claims_in_id_token": True,
                "sub_mode": "hashed_user_id",
                "property_mappings": await self.ensure_property_mappings(),
                "redirect_uris": [],
            },
        )
        return result["pk"]

    async def ensure_application(self, provider_pk: int) -> dict:
        data = await self._get("/core/applications/", params={"name": "platform"})
        if data["results"]:
            return data["results"][0]
        return await self._post(
            "/core/applications/",
            {"name": "platform", "slug": "platform", "provider": provider_pk},
        )

    async def ensure_property_mappings(self) -> list[str]:
        mappings = [
            {
                "name": "platform-org",
                "scope_name": "platform",
                "expression": (
                    "groups = list(request.user.ak_groups.values_list('name', flat=True))\n"
                    "primary = next((g.split(':')[0] for g in groups "
                    "if ':' in g and not g.startswith('grant:')), None)\n"
                    "return {'org': primary}"
                ),
            },
            {
                "name": "platform-roles",
                "scope_name": "platform",
                "expression": (
                    "groups = list(request.user.ak_groups.values_list('name', flat=True))\n"
                    "return {'roles': [g for g in groups if ':' in g and not g.startswith('grant:')]}"
                ),
            },
            {
                "name": "platform-grants",
                "scope_name": "platform",
                "expression": (
                    "groups = list(request.user.ak_groups.values_list('name', flat=True))\n"
                    "return {'grants': [g[len('grant:'):] for g in groups if g.startswith('grant:')]}"
                ),
            },
        ]
        pks = []
        for mapping in mappings:
            data = await self._get("/propertymappings/provider/scope/", params={"name": mapping["name"]})
            if data["results"]:
                pks.append(str(data["results"][0]["pk"]))
            else:
                result = await self._post("/propertymappings/provider/scope/", mapping)
                pks.append(str(result["pk"]))
        return pks

    async def _flow_pk(self, slug: str) -> str:
        data = await self._get("/flows/instances/", params={"slug": slug})
        if not data["results"]:
            raise RuntimeError(f"Authentik flow '{slug}' not found")
        return data["results"][0]["pk"]

    async def _signing_key_pk(self) -> str:
        data = await self._get("/crypto/certificatekeypairs/", params={"has_key": "true"})
        if not data["results"]:
            raise RuntimeError("No Authentik signing key found")
        return data["results"][0]["pk"]

