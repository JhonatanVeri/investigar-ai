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


ARTICULO = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2401.00001v1</id>'
            '<title>Simulated agents for research</title><published>2024-01-01T00:00:00Z</published>'
            '<summary>Resumen.</summary><author><name>Ada Lovelace</name></author></entry></feed>')
INFORME = ("RESPUESTA SIMULADA\n\n## Referencias\n\n"
           "Lovelace, A. (2024). Simulated agents for research. arXiv:2401.00001")


def _respuesta_ia(instruccion):
    """Cada etapa del agente recibe lo que esperaría; el resto, un texto fijo."""
    if "Planificas" in instruccion:
        return '{"preguntas": ["¿Qué se sabe?"], "arxiv": ["research agents"]}'
    return INFORME if "Redactas el informe" in instruccion else "RESPUESTA SIMULADA"


async def _ia_simulada(cliente, peticion, **opciones):
    host = peticion.url.host
    if host == "export.arxiv.org":
        return httpx.Response(200, content=ARTICULO.encode(), request=peticion)
    if host == "api.crossref.org":
        obra = {"title": ["Simulated journal work"], "DOI": "10.1234/sim", "author": [{"family": "Turing"}]}
        return httpx.Response(200, json={"message": {"items": [obra]}}, request=peticion)
    if host not in ("generativelanguage.googleapis.com", "api.groq.com"):
        return await _enviar(cliente, peticion, **opciones)
    cuerpo = json.loads(peticion.content)
    if cuerpo.get("tools") and "sin web" in json.dumps(cuerpo, ensure_ascii=False):
        return httpx.Response(429, json={"error": {"message": "cuota agotada"}}, request=peticion)
    instruccion = cuerpo.get("system_instruction", {}).get("parts", [{}])[0].get("text", "")
    dato = {"candidates": [{"content": {"parts": [{"text": _respuesta_ia(instruccion)}]}, "finishReason": "STOP"}]}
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
