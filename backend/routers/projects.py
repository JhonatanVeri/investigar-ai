"""Proyectos de investigación: agrupan conversaciones, citas y documentos."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.db.database import get_db
from backend.models import Project, User

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


async def proyecto_propio(db: AsyncSession, project_id: int | None, user: User) -> Project | None:
    """None es válido (sin proyecto); un proyecto ajeno o inexistente, no."""
    if project_id is None:
        return None
    proyecto = await db.scalar(select(Project).where(Project.id == project_id, Project.user_id == user.id))
    if not proyecto:
        raise HTTPException(404, "Proyecto no encontrado")
    return proyecto


@router.get("")
async def listar(db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    filas = await db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.name))
    return [{"id": p.id, "name": p.name} for p in filas]


@router.post("", status_code=201)
async def crear(data: ProjectIn, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    proyecto = Project(user_id=user.id, name=data.name.strip())
    db.add(proyecto)
    await db.commit()
    return {"id": proyecto.id, "name": proyecto.name}


@router.patch("/{project_id}")
async def renombrar(project_id: int, data: ProjectIn, db: AsyncSession = Depends(get_db),
                    user: User = Depends(usuario_actual)):
    proyecto = await proyecto_propio(db, project_id, user)
    proyecto.name = data.name.strip()
    await db.commit()
    return {"id": proyecto.id, "name": proyecto.name}


@router.delete("/{project_id}", status_code=204)
async def borrar(project_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    """Sus conversaciones, citas y documentos se conservan, sin proyecto."""
    await db.delete(await proyecto_propio(db, project_id, user))
    await db.commit()
