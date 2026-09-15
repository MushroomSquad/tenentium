from pydantic import ConfigDict

from src.shared.web.web_models import BaseResponseDataModel


class FlowChallengeWebOutputModel(BaseResponseDataModel):
    """
    Сырой challenge Authentik Flow Executor.

    Форма полиморфна — зависит от текущего шага флоу (discriminator `component`,
    см. https://api.goauthentik.io/flow-executor/). Поля Authentik принимаются
    как есть через `extra='allow'`, без объявления каждого варианта отдельно.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True, extra='allow')
