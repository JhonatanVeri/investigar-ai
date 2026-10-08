from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str
    gemini_api_key: str = ""
    groq_api_key: str = ""
    secret_key: str = "dev-secret"
    app_env: str = "development"
    allowed_origins: str = "http://localhost:3000,http://localhost:8080"

    @property
    def origins(self) -> list[str]:
        items = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return items or ["*"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    return Settings()
