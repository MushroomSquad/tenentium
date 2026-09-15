"""Клиент идентификации Authentik: JWKS, Flow Executor, обмен токенов, ROPC-логин."""

from jwt.algorithms import RSAAlgorithm

from src.shared.auth.exceptions import TokenExchangeError
from src.shared.authentik.client import AuthentikAuthMode, BaseAuthentikClient


class AuthClient(BaseAuthentikClient):
    """Клиент идентификации Authentik. Инстанс — Scope.REQUEST."""

    async def get_public_key(self, kid: str):
        """
        Возвращает публичный ключ JWKS по `kid`.

        TODO: кэширование JWKS — точка расширения (Redis, общий для всех
        процессов) — пока каждый вызов идёт в Authentik напрямую, без кэша
        в этом классе.
        """
        response = await self._get('/application/o/platform/jwks/')
        jwks = response.json()
        keys = {key['kid']: RSAAlgorithm.from_jwk(key) for key in jwks.get('keys', [])}
        return keys.get(kid)

    async def get_challenge(self, flow_slug: str, session_id: str | None = None) -> dict:
        """Возвращает текущий challenge флоу (какое поле ввести на этом шаге)."""
        response = await self._get(
            f'/api/v3/flows/executor/{flow_slug}/',
            headers=self._session_headers(session_id),
            timeout=10.0,
        )
        return response.json()

    async def submit_challenge(
        self, flow_slug: str, payload: dict, session_id: str | None = None
    ) -> dict:
        """Отправляет ответ пользователя на текущий challenge флоу."""
        response = await self._post(
            f'/api/v3/flows/executor/{flow_slug}/',
            json=payload,
            headers=self._session_headers(session_id),
            timeout=10.0,
        )
        return response.json()

    async def verify_user_password(self, username: str, password: str) -> dict | None:
        """
        Проверяет логин/пароль через Flow Executor. Возвращает пользователя Authentik или None.

        `self._http_client` — Scope.REQUEST (свой на каждый HTTP-запрос), поэтому
        cookie-сессия этого flow не пересекается с другими параллельными
        логинами — можно вести через общий `_request`, отдельный клиент не нужен.
        Использует `_request` (без `raise_for_status`): нестандартный ответ на
        промежуточном шаге — часть логики самого flow (например, невалидный
        username), а не признак того, что Authentik недоступен; сетевые сбои
        всё равно транслируются в `AuthentikUnavailableError`.
        """
        executor_path = f'/api/v3/flows/executor/{self._settings.flow_slug}/'

        await self._request(
            'GET',
            executor_path,
            params={'query': 'next=/'},
            headers={'Accept': 'application/json'},
        )

        uid_response = await self._request(
            'POST',
            executor_path,
            json={'uid_field': username},
            headers={'Accept': 'application/json'},
        )
        if (
            uid_response.status_code != 200
            or uid_response.json().get('component') != 'ak-stage-password'
        ):
            return None

        password_response = await self._request(
            'POST',
            executor_path,
            json={'password': password},
            headers={'Accept': 'application/json'},
        )
        if password_response.json().get('component') != 'xak-flow-redirect':
            return None

        return await self.get_user_by_username(username)

    async def get_user_by_username(self, username: str) -> dict | None:
        """Пользователь Authentik по username, или None. Admin API (Bearer service_token)."""
        response = await self._get(
            '/api/v3/core/users/', auth=AuthentikAuthMode.SERVICE, params={'username': username}
        )
        results = response.json()['results']
        return results[0] if results else None

    async def get_or_create_app_password(self, user_pk: int, identifier: str) -> str:
        """
        App-password токен пользователя — существующий или новый. Admin API.

        ROPC в Authentik 2024.12 принимает не обычный пароль пользователя, а
        отдельный app-password токен (intent=app_password) — создаём его один
        раз на идентификатор и переиспользуем при следующих логинах.
        """
        response = await self._get(
            '/api/v3/core/tokens/',
            auth=AuthentikAuthMode.SERVICE,
            params={'identifier': identifier, 'intent': 'app_password'},
        )
        if not response.json()['results']:
            await self._post(
                '/api/v3/core/tokens/',
                auth=AuthentikAuthMode.SERVICE,
                json={
                    'identifier': identifier,
                    'intent': 'app_password',
                    'user': user_pk,
                    'expiring': False,
                },
            )
        key_response = await self._get(
            f'/api/v3/core/tokens/{identifier}/view_key/', auth=AuthentikAuthMode.SERVICE
        )
        return key_response.json()['key']

    async def refresh(self, refresh_token: str) -> dict:
        """Обменивает refresh_token на новый access_token."""
        return await self._exchange_token(
            {'grant_type': 'refresh_token', 'refresh_token': refresh_token}
        )

    async def exchange_password(self, username: str, app_password: str) -> dict:
        """
        Обменивает username + app-password на JWT через ROPC (grant_type=password).

        `app_password` — токен из `get_or_create_app_password`, не обычный
        пароль пользователя (см. его докстринг).
        """
        return await self._exchange_token(
            {
                'grant_type': 'password',
                'username': username,
                'password': app_password,
                'scope': 'openid platform',
            }
        )

    async def _exchange_token(self, data: dict) -> dict:
        """
        POST на OAuth2 token endpoint с `client_id`/`client_secret` (см. `AuthentikAuthMode.CLIENT`).

        Не использует `_post` (там `raise_for_status` → `AuthentikUnavailableError`):
        4xx от token endpoint означает невалидные credentials (просроченный
        refresh_token, неверный app-password), а не то, что сам Authentik
        недоступен, поэтому статус проверяется вручную. Сетевые сбои (обрыв
        соединения, таймаут) при этом всё равно транслируются в
        `AuthentikUnavailableError` — через `_request`.
        """
        response = await self._request(
            'POST',
            '/application/o/token/',
            auth=AuthentikAuthMode.CLIENT,
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            timeout=30.0,
        )
        if response.status_code != 200:
            raise TokenExchangeError
        return response.json()

    @staticmethod
    def _session_headers(session_id: str | None) -> dict:
        return {'Cookie': f'authentik_session={session_id}'} if session_id else {}
