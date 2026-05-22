from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://platform:dev@localhost/platform"
    openbao_addr: str = "http://localhost:8200"
    openbao_token: str = ""
    authentik_url: str = "http://localhost:9000"
    authentik_client_id: str = "platform"
    authentik_client_secret: str = ""
    authentik_service_token: str = ""
    authentik_flow_slug: str = "default-authentication-flow"
    enable_temporal: bool = False
    temporal_host: str = "localhost:7233"


settings = Settings()

