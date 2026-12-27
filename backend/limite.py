"""Límites de uso, para que un usuario no agote la cuota ni bloquee a los demás."""
import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.config import get_settings
from backend.models import Usage, User

_ventanas: dict[tuple[int, str], deque] = defaultdict(deque)


def hoy() -> date:
    return datetime.now(timezone(timedelta(hours=get_settings().utc_offset))).date()


async def contar_consulta(user: User, db: AsyncSession):
    """Consultas diarias a los modelos. Se llama cuando la petición ya es válida."""
    limite = get_settings().daily_limit
    consulta = insert(Usage).values(user_id=user.id, day=hoy(), count=1).on_conflict_do_update(
        index_elements=[Usage.user_id, Usage.day], set_={"count": Usage.count + 1}).returning(Usage.count)
    usadas = await db.scalar(consulta)
    await db.commit()
    if limite and not user.is_admin and usadas > limite:
        raise HTTPException(429, f"Alcanzaste el límite de {limite} consultas de hoy")


async def devolver_consulta(user: User, db: AsyncSession):
    """El fallo fue del proveedor: no se le cobra a la persona."""
    await db.execute(update(Usage).where(Usage.user_id == user.id, Usage.day == hoy(), Usage.count > 0)
                     .values(count=Usage.count - 1))
    await db.commit()


def limitar(nombre: str, maximo: int, segundos: int = 60):
    """Peticiones por usuario en una ventana de tiempo, para lo que no gasta cuota diaria."""
    async def dependencia(user: User = Depends(usuario_actual)):
        veces, ahora = _ventanas[(user.id, nombre)], time.monotonic()
        while veces and ahora - veces[0] > segundos:
            veces.popleft()
        if len(veces) >= maximo:
            raise HTTPException(429, "Demasiadas peticiones seguidas; espera un momento")
        veces.append(ahora)
    return dependencia
