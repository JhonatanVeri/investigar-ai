"""Las pruebas usan SIEMPRE una base cuyo nombre termina en _test; se vacía en cada prueba."""
import asyncio
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/investigar_test")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from backend.config import get_settings  # noqa: E402

settings = get_settings()
url = make_url(os.environ.get("TEST_DATABASE_URL") or settings.database_url)
if not url.database.endswith("_test"):
    url = url.set(database="investigar_test")
settings.database_url = url.render_as_string(hide_password=False)
settings.gemini_api_key, settings.groq_api_key = "clave-falsa", "clave-falsa"
settings.secret_key = "x" * 64
settings.allowed_hosts = "localhost"


async def _crear_base():
    motor = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with motor.connect() as c:
        if not await c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}):
            await c.execute(text(f'CREATE DATABASE "{url.database}"'))
    await motor.dispose()


asyncio.run(_crear_base())

from fastapi.testclient import TestClient  # noqa: E402

from backend import limite  # noqa: E402
from backend.db.database import Base, engine  # noqa: E402
from backend.routers import auth as auth_router  # noqa: E402
from main import app  # noqa: E402

CLAVE = "clave-de-prueba-1"
# el driver async necesita este bucle en Windows
OPCIONES = {"loop_factory": asyncio.SelectorEventLoop} if sys.platform == "win32" else {}


@pytest.fixture(scope="session")
def servidor():
    with TestClient(app, base_url="http://localhost", backend_options=OPCIONES) as c:
        yield c


@pytest.fixture
def cliente(servidor):
    """Devuelve una fábrica de navegadores independientes sobre una base vacía."""
    async def vaciar():
        async with engine.begin() as con:
            tablas = ", ".join(Base.metadata.tables)
            await con.execute(text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE"))

    servidor.portal.call(vaciar)
    auth_router._fallos.clear()
    limite._ventanas.clear()

    def nuevo(ip="127.0.0.1"):
        c = TestClient(app, client=(ip, 5000), base_url="http://localhost")
        c.portal = servidor.portal
        return c

    return nuevo


@pytest.fixture
def admin(cliente):
    c = cliente()
    assert c.post("/api/auth/registro", json={"usuario": "ana", "clave": CLAVE}).status_code == 200
    return c


@pytest.fixture
def usuario(admin, cliente):
    assert admin.post("/api/admin/usuarios", json={"usuario": "beto", "clave": CLAVE}).status_code == 201
    c = cliente("10.0.0.2")
    assert c.post("/api/auth/login", json={"usuario": "beto", "clave": CLAVE}).status_code == 200
    return c
