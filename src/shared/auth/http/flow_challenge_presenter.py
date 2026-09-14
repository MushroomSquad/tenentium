from src.shared.auth.http.flow_challenge_web_models import FlowChallengeWebOutputModel


class FlowChallengePresenter:
    def present(self, challenge: dict) -> FlowChallengeWebOutputModel:
        return FlowChallengeWebOutputModel(**challenge)
