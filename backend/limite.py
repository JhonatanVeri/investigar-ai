"""Límite diario de consultas a los modelos, para que un usuario no agote la cuota de todos."""
from datetime import date

from fastapi import Depends, HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.config import get_settings
from backend.db.database import get_db
from backend.models import Usage, User


async def contar_consulta(user: User = Depends(usuario_actual), db: AsyncSession = Depends(get_db)):
    limite = get_settings().daily_limit
    consulta = insert(Usage).values(user_id=user.id, day=date.today(), count=1).on_conflict_do_update(
        index_elements=[Usage.user_id, Usage.day], set_={"count": Usage.count + 1}).returning(Usage.count)
    usadas = await db.scalar(consulta)
    await db.commit()
    if limite and not user.is_admin and usadas > limite:
        raise HTTPException(429, f"Alcanzaste el límite de {limite} consultas de hoy")
