import asyncio
import time
from datetime import datetime, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import (COOKIE, DURACION, cifrar, coincide, crear_token, leer_usuario,
                          mismo_origen, usuario_con_sesion, validar_clave, validar_usuario)
from backend.config import get_settings
from backend.db.database import get_db
from backend.models import Citation, Session, User

router = APIRouter(prefix="/api/auth", tags=["auth"])
LOCALES = {"127.0.0.1", "::1"}
MAX_INTENTOS, MAX_POR_IP, VENTANA = 5, 20, 300
_fallos: dict[str, list[float]] = {}


class Credenciales(BaseModel):
    usuario: str = Field(max_length=64)
    clave: str = Field(max_length=200)


@lru_cache
def _senuelo() -> str:
    return cifrar("x" * 16)


def _entrar(respuesta: Response, request: Request, usuario: User):
    respuesta.set_cookie(COOKIE, crear_token(usuario), max_age=DURACION, httponly=True,
                         samesite="strict", secure=get_settings().cookie_secure or request.url.scheme == "https")


def _ip(request: Request) -> str:
    """Detrás de un proxy, la última dirección de X-Forwarded-For es la que puso el proxy."""
    reenviada = request.headers.get("x-forwarded-for", "")
    if get_settings().trust_forwarded and reenviada:
        return reenviada.split(",")[-1].strip()
    return request.client.host


def _recientes(clave: str, ahora: float) -> list[float]:
    for vieja in [k for k, v in _fallos.items() if not v or ahora - v[-1] >= VENTANA]:
        del _fallos[vieja]
    return [t for t in _fallos.get(clave, []) if ahora - t < VENTANA]


async def _hay_usuarios(db: AsyncSession) -> bool:
    return bool(await db.scalar(select(func.count()).select_from(User)))


@router.get("/estado")
async def estado(request: Request, db: AsyncSession = Depends(get_db)):
    usuario = await leer_usuario(request, db)
    primera = not usuario and not await _hay_usuarios(db)
    return {"usuario": usuario.username if usuario else None, "primera_vez": primera,
            "admin": bool(usuario and usuario.is_admin),
            "cambiar_clave": bool(usuario and usuario.must_change_password)}


@router.post("/registro", dependencies=[Depends(mismo_origen)])
async def registro(data: Credenciales, request: Request, response: Response,
                   db: AsyncSession = Depends(get_db)):
    """Solo crea la PRIMERA cuenta y solo desde este equipo."""
    s = get_settings()  # dentro de Docker el navegador no llega como 127.0.0.1
    if not s.web_registration or not (s.local_proxy or request.client.host in LOCALES):
        raise HTTPException(403, "La primera cuenta se crea desde el equipo del servidor")
    await db.execute(select(func.pg_advisory_xact_lock(0)))  # dos registros a la vez no crean dos administradores
    if await _hay_usuarios(db):
        raise HTTPException(403, "El registro está cerrado")
    nombre = validar_usuario(data.usuario)
    validar_clave(data.clave)
    usuario = User(username=nombre, password_hash=cifrar(data.clave), is_admin=True,
                   last_login=datetime.now(timezone.utc))
    db.add(usuario)
    await db.flush()
    # el historial que ya existía pasa a la primera cuenta
    # updated_at se fija a sí mismo para que onupdate no ponga la fecha de hoy
    await db.execute(update(Session).where(Session.user_id.is_(None))
                     .values(user_id=usuario.id, updated_at=Session.updated_at))
    await db.execute(update(Citation).where(Citation.user_id.is_(None)).values(user_id=usuario.id))
    await db.commit()
    _entrar(response, request, usuario)
    return {"usuario": usuario.username}


@router.post("/login", dependencies=[Depends(mismo_origen)])
async def login(data: Credenciales, request: Request, response: Response,
                db: AsyncSession = Depends(get_db)):
    ahora, ip = time.time(), _ip(request)
    origen, por_ip = f"{ip}:{data.usuario.strip().lower()}", f"ip:{ip}"
    recientes, todos = _recientes(origen, ahora), _recientes(por_ip, ahora)
    if len(recientes) >= MAX_INTENTOS or len(todos) >= MAX_POR_IP:
        raise HTTPException(429, "Demasiados intentos. Espera 5 minutos")
    _fallos[origen] = recientes + [ahora]  # se cuenta antes de verificar
    _fallos[por_ip] = todos + [ahora]
    usuario = await db.scalar(select(User).where(User.username == data.usuario.strip().lower()))
    # se calcula siempre: el tiempo de respuesta no revela qué usuarios existen
    valida = await asyncio.to_thread(coincide, data.clave, usuario.password_hash if usuario else _senuelo())
    if not usuario or not valida:
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    if not usuario.active:
        raise HTTPException(403, "Tu cuenta está desactivada. Habla con el administrador")
    _fallos.pop(origen, None)
    _fallos[por_ip].pop()  # un ingreso correcto no cuenta contra la dirección
    usuario.last_login = datetime.now(timezone.utc)
    await db.commit()
    _entrar(response, request, usuario)
    return {"usuario": usuario.username}


@router.post("/logout", dependencies=[Depends(mismo_origen)])
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Cierra la sesión en todos los dispositivos: una copia de la cookie deja de servir."""
    usuario = await leer_usuario(request, db)
    if usuario:
        usuario.session_version += 1
        await db.commit()
    response.delete_cookie(COOKIE)
    return {"ok": True}


class CambioClave(BaseModel):
    actual: str = Field(max_length=200)
    nueva: str = Field(max_length=200)


@router.post("/clave")
async def cambiar_clave(data: CambioClave, request: Request, response: Response,
                        usuario: User = Depends(usuario_con_sesion), db: AsyncSession = Depends(get_db)):
    origen, ahora = f"clave:{usuario.id}", time.time()
    recientes = [t for t in _fallos.get(origen, []) if ahora - t < VENTANA]
    if len(recientes) >= MAX_INTENTOS:
        raise HTTPException(429, "Demasiados intentos. Espera 5 minutos")
    if not await asyncio.to_thread(coincide, data.actual, usuario.password_hash):
        _fallos[origen] = recientes + [ahora]
        raise HTTPException(400, "La contraseña actual no es correcta")
    validar_clave(data.nueva)
    if usuario.must_change_password and data.nueva == data.actual:
        raise HTTPException(422, "La nueva contraseña debe ser distinta de la temporal")
    _fallos.pop(origen, None)
    usuario.password_hash = await asyncio.to_thread(cifrar, data.nueva)
    usuario.must_change_password = False
    await db.commit()
    _entrar(response, request, usuario)  # las demás sesiones quedan cerradas
    return {"ok": True}
