from src.shared.exceptions import InfrastructureError


class AuthError(InfrastructureError):
    """Базовая ошибка аутентификации."""

    detail = 'Authentication error'
    ru_detail = 'Ошибка аутентификации'


class MissingTokenError(AuthError):
    """В запросе не передан bearer-токен."""

    detail = 'Missing token'
    ru_detail = 'Токен не предоставлен'


class InvalidTokenError(AuthError):
    """Токен не проходит декодирование или верификацию подписи."""

    detail = 'Invalid token'
    ru_detail = 'Невалидный токен'


class TokenExpiredError(AuthError):
    """Токен истёк."""

    detail = 'Token expired'
    ru_detail = 'Токен истёк'


class UnknownSigningKeyError(AuthError):
    """`kid` токена не найден среди опубликованных ключей JWKS."""

    detail = 'Unknown signing key'
    ru_detail = 'Неизвестный ключ подписи'


class MissingOrgClaimError(AuthError):
    """В валидном токене отсутствует claim `org`."""

    detail = 'Missing org claim'
    ru_detail = 'В токене отсутствует org claim'


class TokenExchangeError(AuthError):
    """Обмен токена (refresh/ROPC) через Authentik завершился ошибкой."""

    detail = 'Token exchange failed'
    ru_detail = 'Не удалось обменять токен'


class InvalidCredentialsError(AuthError):
    """Логин/пароль не прошли проверку через flow executor."""

    detail = 'Invalid credentials'
    ru_detail = 'Неверный логин или пароль'
