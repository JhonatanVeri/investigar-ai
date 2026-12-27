from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import re
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    # extra="ignore": un .env antiguo con variables que ya no existen no impide arrancar
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parent.parent / ".env",
                                      env_file_encoding="utf-8", extra="ignore")

    database_url: str
    gemini_api_key: str = ""
    groq_api_key: str = ""
    secret_key: str = "dev-secret"
    allowed_origins: str = "http://localhost:8080,http://127.0.0.1:8080"
    allowed_hosts: str = "localhost,127.0.0.1"
    sql_echo: bool = False
    lan_host: str = ""  # lo define start-red.ps1
    secret_dir: str = ""     # carpeta para .secret_key (volumen en Docker)
    local_proxy: bool = False  # el puerto solo se publica en este equipo (docker-compose)
    daily_limit: int = 200  # consultas por usuario y día; 0 = sin límite
    utc_offset: int = -5    # el día del límite cambia a medianoche de Colombia
    trust_forwarded: bool = False  # hay un proxy delante: la IP real va en X-Forwarded-For
    # despliegue con HTTPS
    cookie_secure: bool = False
    web_registration: bool = True
    admin_user: str = ""
    admin_password: str = ""
    render_external_hostname: str = ""

    @field_validator("database_url")
    @classmethod
    def _driver_async(cls, url: str) -> str:
        # muchos proveedores entregan postgres://… sin indicar el driver
        return re.sub(r"^postgres(ql)?://", "postgresql+asyncpg://", url)
    expose_docs: bool = False

    @field_validator("gemini_api_key", "groq_api_key")
    @classmethod
    def _sin_ejemplos(cls, clave: str) -> str:
        return "" if "TU_CLAVE" in clave else clave

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        # El .env del proyecto tiene prioridad sobre las variables del sistema.
        # En un despliegue no hay .env y se usan las variables de entorno.
        return init_settings, dotenv_settings, env_settings, file_secret_settings

    @property
    def hosts(self) -> list[str]:
        return [h.strip() for h in f"{self.allowed_hosts},{self.lan_host},{self.render_external_hostname}".split(",") if h.strip()]

    @property
    def origins(self) -> list[str]:
        items = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return items or ["*"]



@lru_cache
def get_settings() -> Settings:
    return Settings()
