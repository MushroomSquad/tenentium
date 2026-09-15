from src.shared.auth.http.token_web_models import TokenWebOutputModel


class TokenPresenter:
    def present(self, token_response: dict) -> TokenWebOutputModel:
        return TokenWebOutputModel(
            access_token=token_response['access_token'],
            token_type=token_response['token_type'],
            expires_in=token_response['expires_in'],
            refresh_token=token_response.get('refresh_token'),
        )
