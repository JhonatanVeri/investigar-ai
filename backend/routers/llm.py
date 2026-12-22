"""Proxy hacia Gemini y Groq: las claves del .env nunca salen del servidor."""
import re

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from backend.auth import usuario_actual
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


@router.post("/gemini/{model}")
async def gemini(model: str, body: dict, request: Request):
    if not re.fullmatch(r"gemini-[a-z0-9.\-]+", model):
        return _error(400, "Modelo no permitido")
    key = request.headers.get("x-api-key") or get_settings().gemini_api_key
    if not key:
        return _error(400, "Falta la clave de Gemini")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    return await _reenviar(url, {"x-goog-api-key": key}, body)


@router.post("/groq")
async def groq(body: dict, request: Request):
    key = request.headers.get("x-api-key") or get_settings().groq_api_key
    if not key:
        return _error(400, "Falta la clave de Groq")
    url = "https://api.groq.com/openai/v1/chat/completions"
    return await _reenviar(url, {"Authorization": f"Bearer {key}"}, body)
