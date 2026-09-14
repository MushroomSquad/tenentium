from typing import Protocol


class ISecretsVaultPort(Protocol):
    """
    Порт хранилища секретов.

    Application-слой зависит от этого протокола, а не от конкретной
    реализации (например, `infrastructure.adapters.outbound.openbao.OpenBaoClient`) —
    это позволяет подменить адаптер (другое хранилище, фейк в тестах) без изменения use case'ов.

    `read_integration`/`write_integration`/`read_ops`/`write_ops`/`read_config`/
    `write_config` — вспомогательные методы для типизированных namespace'ов
    внутри тенанта (используются продуктовым кодом поверх этого kernel'а,
    например для хранения настроек внешних интеграций); сам kernel их не
    вызывает нигде, кроме как через use case'ы `list_secrets`/`read_secret`/
    `write_secret`/`delete_secret`, которые работают с произвольным путём.
    """

    def read_integration(self, org_slug: str, integration_type: str) -> dict: ...

    def write_integration(self, org_slug: str, integration_type: str, data: dict) -> None: ...

    def read_ops(self, org_slug: str, path: str) -> dict: ...

    def write_ops(self, org_slug: str, path: str, data: dict) -> None: ...

    def read_config(self, org_slug: str, key: str) -> dict: ...

    def write_config(self, org_slug: str, key: str, data: dict) -> None: ...

    def list_path(self, path: str) -> list[str]:
        """Список ключей по пути. Возвращает [], если пути не существует."""
        ...

    def read_secret(self, path: str) -> dict | None:
        """Читает последнюю версию секрета. Возвращает None, если не найден."""
        ...

    def write_secret(self, path: str, data: dict) -> None: ...

    def delete_secret(self, path: str) -> None:
        """Удаляет секрет со всеми версиями и метаданными."""
        ...

    def delete_tenant_secrets(self, org_slug: str) -> None:
        """Удаляет все секреты и политику тенанта. Best-effort."""
        ...
