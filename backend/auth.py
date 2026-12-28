"""Usuarios: contraseñas con scrypt y cookie de sesión firmada."""
import base64
import hashlib
import hmac
import re
import secrets
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.db.database import get_db
from backend.models import User

COOKIE = "investigar_sesion"
DURACION = 7 * 24 * 3600
MIN_CLAVE = 10


@lru_cache
def _secreto() -> bytes:
    """SECRET_KEY del .env; si es débil o de ejemplo, se genera una y se guarda."""
    clave = get_settings().secret_key
    if len(clave) >= 32 and "cambia" not in clave.lower():
        return clave.encode()
    carpeta = get_settings().secret_dir or Path(__file__).resolve().parent.parent
    archivo = Path(carpeta) / ".secret_key"
    if not archivo.exists():
        archivo.write_text(secrets.token_hex(32), encoding="ascii")
    return archivo.read_text(encoding="ascii").strip().encode()


def _scrypt(clave: str, sal: bytes) -> bytes:
    return hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1)


def cifrar(clave: str) -> str:
    sal = secrets.token_bytes(16)
    return base64.b64encode(sal + _scrypt(clave, sal)).decode()


def coincide(clave: str, guardado: str) -> bool:
    datos = base64.b64decode(guardado)
    return hmac.compare_digest(_scrypt(clave, datos[:16]), datos[16:])


def _firma(cuerpo: str, usuario: User) -> str:
    # incluye el hash y la versión: cambiar la contraseña o cerrar sesión anula los tokens anteriores
    huella = f"{usuario.password_hash}.{usuario.session_version}"
    return hmac.new(_secreto(), f"{cuerpo}.{huella}".encode(), hashlib.sha256).hexdigest()


def crear_token(usuario: User) -> str:
    cuerpo = f"{usuario.id}.{int(time.time()) + DURACION}"
    return f"{cuerpo}.{_firma(cuerpo, usuario)}"


async def leer_usuario(request: Request, db: AsyncSession) -> User | None:
    try:
        uid, expira, firma = request.cookies.get(COOKIE, "").split(".")
        if int(expira) < time.time():
            return None
        usuario = await db.get(User, int(uid))
    except ValueError:
        return None
    if usuario and usuario.active and hmac.compare_digest(firma, _firma(f"{uid}.{expira}", usuario)):
        return usuario
    return None


def mismo_origen(request: Request):
    """Impide que otra web abierta en el navegador haga cambios o gaste las claves."""
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        if origin not in get_settings().origins:
            raise HTTPException(status_code=403, detail="Origen no permitido")


async def usuario_con_sesion(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    if request.method != "GET":
        mismo_origen(request)
    usuario = await leer_usuario(request, db)
    if not usuario:
        raise HTTPException(status_code=401, detail="Inicia sesión")
    return usuario


async def usuario_actual(usuario: User = Depends(usuario_con_sesion)) -> User:
    """Con una contraseña temporal no se puede usar la app hasta cambiarla."""
    if usuario.must_change_password:
        raise HTTPException(status_code=403, detail="Cambia tu contraseña para continuar")
    return usuario


async def administrador(usuario: User = Depends(usuario_actual)) -> User:
    if not usuario.is_admin:
        raise HTTPException(status_code=403, detail="Solo para el administrador")
    return usuario


def validar_usuario(nombre: str) -> str:
    nombre = nombre.strip().lower()
    if not re.fullmatch(r"[\w.@-]{3,64}", nombre):
        raise HTTPException(422, "El usuario debe tener de 3 a 64 letras, números, punto o guion")
    return nombre


def validar_clave(clave: str):
    if len(clave) < MIN_CLAVE:
        raise HTTPException(422, f"La contraseña debe tener al menos {MIN_CLAVE} caracteres")


async def crear_admin_inicial(db: AsyncSession):
    """En un servidor sin registro web, la primera cuenta sale de ADMIN_USER y ADMIN_PASSWORD."""
    s = get_settings()
    if not (s.admin_user and s.admin_password) or await db.scalar(select(User.id).limit(1)):
        return
    if len(s.admin_password) < MIN_CLAVE:
        print(f"AVISO: ADMIN_PASSWORD debe tener al menos {MIN_CLAVE} caracteres")
        return
    db.add(User(username=s.admin_user.strip().lower(), password_hash=cifrar(s.admin_password), is_admin=True))
    await db.commit()
