from pydantic import BaseModel, ConfigDict


class BaseAuthentikModel(BaseModel):
    """
    Базовая модель ответов Authentik REST API.

    `extra='ignore'`: Authentik-ответы содержат много полей, которые нам не
    нужны — каждая конкретная модель описывает только то, что реально
    использует, остальное отбрасывается, а не валится ошибкой валидации.
    """

    model_config = ConfigDict(extra='ignore')

    def to_entity(self):
        raise NotImplementedError('to_entity method not implemented in base class')
