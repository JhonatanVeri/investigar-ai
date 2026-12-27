"""Gestión de usuarios. No muestra conversaciones ni citas (restablecer una clave sí permite entrar en la cuenta)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import administrador, cifrar, validar_clave, validar_usuario
from backend.db.database import get_db
from backend.limite import hoy
from backend.tipos import Id
from backend.models import Session, Usage, User

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(administrador)])


class NuevoUsuario(BaseModel):
    usuario: str = Field(max_length=64)
    clave: str = Field(max_length=200)


class Cambios(BaseModel):
    activo: bool | None = None
    clave: str | None = Field(default=None, max_length=200)


@router.get("/usuarios")
async def listar(db: AsyncSession = Depends(get_db)):
    filas = await db.execute(
        select(User, func.count(Session.id)).outerjoin(Session, Session.user_id == User.id)
        .group_by(User.id).order_by(User.id))
    usadas = dict((await db.execute(select(Usage.user_id, Usage.count).where(Usage.day == hoy()))).all())
    return [{"id": u.id, "usuario": u.username, "admin": u.is_admin, "activo": u.active,
             "ultimo_ingreso": u.last_login, "conversaciones": n, "consultas_hoy": usadas.get(u.id, 0)} for u, n in filas]


@router.post("/usuarios", status_code=201)
async def crear(data: NuevoUsuario, db: AsyncSession = Depends(get_db)):
    nombre = validar_usuario(data.usuario)
    validar_clave(data.clave)
    if await db.scalar(select(User.id).where(User.username == nombre)):
        raise HTTPException(409, "Ese usuario ya existe")
    db.add(User(username=nombre, password_hash=cifrar(data.clave)))
    try:
        await db.commit()
    except IntegrityError:  # dos altas del mismo nombre a la vez
        raise HTTPException(409, "Ese usuario ya existe")
    return {"usuario": nombre}


@router.patch("/usuarios/{user_id}")
async def cambiar(user_id: Id, data: Cambios, db: AsyncSession = Depends(get_db)):
    usuario = await db.get(User, user_id)
    if not usuario:
        raise HTTPException(404, "Usuario no encontrado")
    if usuario.is_admin:  # la cuenta propia se cambia con la contraseña actual
        raise HTTPException(400, "La cuenta administradora no se modifica desde aquí")
    if data.activo is not None:
        usuario.active = data.activo
    if data.clave is not None:
        validar_clave(data.clave)
        usuario.password_hash = cifrar(data.clave)
    await db.commit()
    return {"ok": True}


@router.delete("/usuarios/{user_id}", status_code=204)
async def borrar(user_id: Id, db: AsyncSession = Depends(get_db)):
    """Elimina la cuenta y todo lo suyo (la base lo borra en cascada)."""
    usuario = await db.get(User, user_id)
    if not usuario:
        raise HTTPException(404, "Usuario no encontrado")
    if usuario.is_admin:
        raise HTTPException(400, "La cuenta administradora no se puede eliminar")
    await db.execute(delete(User).where(User.id == user_id))
    await db.commit()
