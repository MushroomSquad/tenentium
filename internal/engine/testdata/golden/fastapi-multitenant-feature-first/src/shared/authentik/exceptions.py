from src.shared.exceptions import InfrastructureError


class AuthentikUnavailableError(InfrastructureError):
    """
    Authentik недоступен: сеть, таймаут, либо сам сервис ответил ошибкой.

    Это не про то, что ТЕКУЩИЙ запрос не прошёл аутентификацию (для этого
    есть `AuthError` и его наследники в `shared.auth`) — это про то, что
    внешний сервис Authentik не смог ответить на HTTP-вызов. Кидается
    транспортным слоем (`BaseAuthentikClient`) и относится к любому
    Authentik-адаптеру, а не только к идентификации.
    """

    detail = 'Authentik is unavailable'
    ru_detail = 'Сервис Authentik недоступен'
