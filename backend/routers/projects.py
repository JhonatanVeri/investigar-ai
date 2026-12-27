"""Proyectos de investigación: agrupan conversaciones, citas y documentos."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.db.database import get_db
from backend.models import Citation, Document, Project, Session, User
from backend.tipos import Id

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # "   " no es un nombre
    name: str = Field(min_length=1, max_length=120)
    instructions: str = Field(default="", max_length=8000)


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    instructions: str | None = Field(default=None, max_length=8000)


def _ficha(p: Project, **cuentas) -> dict:
    return {"id": p.id, "name": p.name, "instructions": p.instructions, **cuentas}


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
    cuentas = {}
    for clave, modelo in (("conversaciones", Session), ("documentos", Document), ("citas", Citation)):
        filas = await db.execute(select(modelo.project_id, func.count())
                                 .where(modelo.user_id == user.id).group_by(modelo.project_id))
        cuentas[clave] = dict(filas.all())
    proyectos = await db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.name))
    return [_ficha(p, **{clave: n.get(p.id, 0) for clave, n in cuentas.items()}) for p in proyectos]


@router.post("", status_code=201)
async def crear(data: ProjectIn, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    proyecto = Project(user_id=user.id, name=data.name, instructions=data.instructions)
    db.add(proyecto)
    await db.commit()
    return _ficha(proyecto)


@router.patch("/{project_id}")
async def editar(project_id: Id, data: ProjectUpdate, db: AsyncSession = Depends(get_db),
                 user: User = Depends(usuario_actual)):
    proyecto = await proyecto_propio(db, project_id, user)
    for campo, valor in data.model_dump(exclude_none=True).items():
        setattr(proyecto, campo, valor)
    await db.commit()
    return _ficha(proyecto)


@router.delete("/{project_id}", status_code=204)
async def borrar(project_id: Id, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    """Sus conversaciones, citas y documentos se conservan, sin proyecto."""
    await db.delete(await proyecto_propio(db, project_id, user))
    await db.commit()
