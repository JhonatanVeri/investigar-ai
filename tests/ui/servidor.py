"""Servidor para la prueba de interfaz: base *_test vacía y una IA simulada en lugar de Gemini y Groq."""
import asyncio
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/investigar_test")

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from backend.config import get_settings  # noqa: E402

PUERTO = int(sys.argv[1])
s = get_settings()
url = make_url(s.database_url).set(database="investigar_ui_test")  # nunca la base real
s.database_url = url.render_as_string(hide_password=False)
s.gemini_api_key, s.groq_api_key = "clave-falsa", "clave-falsa"
s.secret_key, s.allowed_hosts = "x" * 64, "127.0.0.1"
s.web_registration, s.admin_user, s.admin_password = True, "", ""

_enviar = httpx.AsyncClient.send


async def _ia_simulada(cliente, peticion, **opciones):
    if peticion.url.host not in ("generativelanguage.googleapis.com", "api.groq.com"):
        return await _enviar(cliente, peticion, **opciones)
    dato = {"candidates": [{"content": {"parts": [{"text": "RESPUESTA SIMULADA"}]}, "finishReason": "STOP"}]}
    if "stream" in str(peticion.url):
        return httpx.Response(200, content=f"data: {json.dumps(dato)}\n\n".encode(), request=peticion)
    return httpx.Response(200, json=dato, request=peticion)


httpx.AsyncClient.send = _ia_simulada


async def base_vacia():
    motor = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with motor.connect() as c:
        await c.execute(text("DROP DATABASE IF EXISTS investigar_ui_test WITH (FORCE)"))
        await c.execute(text("CREATE DATABASE investigar_ui_test"))
    await motor.dispose()


asyncio.run(base_vacia())

import uvicorn  # noqa: E402

from main import app  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
