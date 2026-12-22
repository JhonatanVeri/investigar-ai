"""Proxy hacia Gemini y Groq: las claves del .env nunca salen del servidor."""
import json
import re

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse

from backend.auth import usuario_actual
from backend.limite import contar_consulta
from backend.config import get_settings


router = APIRouter(prefix="/api/llm", tags=["llm"], dependencies=[Depends(usuario_actual)])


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


@router.post("/gemini/{model}", dependencies=[Depends(contar_consulta)])
async def gemini(model: str, body: dict, request: Request, stream: bool = False):
    if not re.fullmatch(r"gemini-[a-z0-9.\-]+", model):
        return _error(400, "Modelo no permitido")
    key = request.headers.get("x-api-key") or get_settings().gemini_api_key
    if not key:
        return _error(400, "Falta la clave de Gemini")
    base = f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
    if stream:
        return await _transmitir(f"{base}:streamGenerateContent?alt=sse", {"x-goog-api-key": key}, body)
    return await _reenviar(f"{base}:generateContent", {"x-goog-api-key": key}, body)


@router.post("/groq", dependencies=[Depends(contar_consulta)])
async def groq(body: dict, request: Request):
    key = request.headers.get("x-api-key") or get_settings().groq_api_key
    if not key:
        return _error(400, "Falta la clave de Groq")
    url = "https://api.groq.com/openai/v1/chat/completions"
    envio = _transmitir if body.get("stream") else _reenviar
    return await envio(url, {"Authorization": f"Bearer {key}"}, body)
