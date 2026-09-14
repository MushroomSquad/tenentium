from dishka import Provider, Scope, provide, provide_all

from src.shared.auth.client import AuthClient
from src.shared.auth.http.dependencies import RequestAuthenticator
from src.shared.auth.http.flow_challenge_presenter import FlowChallengePresenter
from src.shared.auth.http.token_presenter import TokenPresenter


class AuthProvider(Provider):
    scope = Scope.REQUEST

    request_authenticator = provide(RequestAuthenticator)

    clients = provide(AuthClient)

    presenters = provide_all(
        TokenPresenter,
        FlowChallengePresenter,
        scope=Scope.APP,
    )
