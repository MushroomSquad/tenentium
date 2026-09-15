from src.shared.exceptions import InfrastructureError


class OpenBaoError(InfrastructureError):
    """Базовая ошибка при работе с OpenBao."""

    detail = 'OpenBao operation failed'
    ru_detail = 'Ошибка при работе с хранилищем секретов'


class OpenBaoSecretNotFoundError(OpenBaoError):
    """Секрет или путь не найден в OpenBao."""

    detail = 'Secret not found'
    ru_detail = 'Секрет не найден'


class OpenBaoConnectionError(OpenBaoError):
    """OpenBao недоступен: сеть, таймаут, либо сам сервис не отвечает (sealed/down)."""

    detail = 'OpenBao is unavailable'
    ru_detail = 'Хранилище секретов недоступно'


class OpenBaoPermissionDeniedError(OpenBaoError):
    """Токену клиента отказано в доступе к пути в OpenBao (протухший/неверный токен, ACL)."""

    detail = 'OpenBao permission denied'
    ru_detail = 'Отказано в доступе к хранилищу секретов'


class OpenBaoUnexpectedError(OpenBaoError):
    """Любая другая ошибка Vault API, не подпадающая под более узкие категории выше."""

    detail = 'Unexpected OpenBao error'
    ru_detail = 'Непредвиденная ошибка хранилища секретов'
