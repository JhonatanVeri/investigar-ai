"""Proxy hacia Gemini y Groq: las claves del .env nunca salen del servidor."""
import json
import re

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.config import get_settings
from backend.db.database import get_db
from backend.limite import contar_consulta, devolver_consulta
from backend.models import User


router = APIRouter(prefix="/api/llm", tags=["llm"], dependencies=[Depends(usuario_actual)])


# solo se reenvía lo que la aplicación usa: las claves son del servidor
MODELOS_GROQ = {"openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"}
MAX_TOKENS = 8192


def _numero(valor, maximo, defecto):
    return min(valor, maximo) if isinstance(valor, (int, float)) and valor >= 0 else defecto


def _limpiar_gemini(body: dict) -> dict:
    limpio = {k: body[k] for k in ("system_instruction", "contents") if k in body}
    config = body.get("generationConfig") or {}
    limpio["generationConfig"] = {"temperature": _numero(config.get("temperature"), 1, 0.7),
                                  "maxOutputTokens": _numero(config.get("maxOutputTokens"), MAX_TOKENS, MAX_TOKENS)}
    if body.get("tools"):
        limpio["tools"] = [{"google_search": {}}]
    return limpio


def _error(status: int, mensaje: str) -> JSONResponse:
    return JSONResponse({"error": {"message": mensaje}}, status_code=status)


async def _reenviar(url: str, headers: dict, body: dict) -> JSONResponse:
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            r = await client.post(url, headers=headers, json=body)
        return JSONResponse(r.json(), status_code=r.status_code)
    except (httpx.HTTPError, ValueError) as e:
        return _error(502, f"El proveedor no respondió correctamente ({type(e).__name__})")


async def _transmitir(url: str, headers: dict, body: dict):
    """Reenvía los eventos del proveedor según llegan (SSE)."""
    client = httpx.AsyncClient(timeout=httpx.Timeout(45, connect=10))
    try:
        r = await client.send(client.build_request("POST", url, headers=headers, json=body), stream=True)
    except httpx.HTTPError as e:
        await client.aclose()
        return _error(502, f"El proveedor no respondió ({type(e).__name__})")
    if r.status_code != 200:
        cuerpo = await r.aread()
        await client.aclose()
        try:
            return JSONResponse(json.loads(cuerpo), status_code=r.status_code)
        except ValueError:
            return _error(r.status_code, "El proveedor rechazó la petición")

    async def eventos():
        try:
            async for trozo in r.aiter_bytes():
                yield trozo
        except httpx.HTTPError:
            yield b'data: {"error": {"message": "Se interrumpio la respuesta"}}\n\n'
        finally:
            await r.aclose()
            await client.aclose()

    return StreamingResponse(eventos(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


async def _cobrar(respuesta, user: User, db: AsyncSession):
    if respuesta.status_code >= 500:
        await devolver_consulta(user, db)
    return respuesta


@router.post("/gemini/{model}")
async def gemini(model: str, body: dict, request: Request, stream: bool = False,
                 user: User = Depends(usuario_actual), db: AsyncSession = Depends(get_db)):
    if not re.fullmatch(r"gemini-[a-z0-9.\-]+", model):
        return _error(400, "Modelo no permitido")
    key = request.headers.get("x-api-key") or get_settings().gemini_api_key
    if not key:
        return _error(400, "Falta la clave de Gemini")
    await contar_consulta(user, db)
    body = _limpiar_gemini(body)
    base = f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
    if stream:
        return await _cobrar(await _transmitir(f"{base}:streamGenerateContent?alt=sse", {"x-goog-api-key": key}, body), user, db)
    return await _cobrar(await _reenviar(f"{base}:generateContent", {"x-goog-api-key": key}, body), user, db)


@router.post("/groq")
async def groq(body: dict, request: Request,
               user: User = Depends(usuario_actual), db: AsyncSession = Depends(get_db)):
    key = request.headers.get("x-api-key") or get_settings().groq_api_key
    if not key:
        return _error(400, "Falta la clave de Groq")
    if body.get("model") not in MODELOS_GROQ:
        return _error(400, "Modelo no permitido")
    body = {"model": body["model"], "messages": body.get("messages"), "stream": bool(body.get("stream")),
            "temperature": _numero(body.get("temperature"), 1, 0.7),
            "max_tokens": _numero(body.get("max_tokens"), MAX_TOKENS, 4096)}
    await contar_consulta(user, db)
    url = "https://api.groq.com/openai/v1/chat/completions"
    envio = _transmitir if body.get("stream") else _reenviar
    return await _cobrar(await envio(url, {"Authorization": f"Bearer {key}"}, body), user, db)
