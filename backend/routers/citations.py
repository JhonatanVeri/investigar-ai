from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from backend.db.database import get_db
from backend.auth import usuario_actual
from backend.models import Citation, User
from backend.routers.projects import proyecto_propio
from backend.tipos import Id

router = APIRouter(prefix="/api/citations", tags=["citations"])


class CitationCreate(BaseModel):
    title: str = Field(max_length=1000)
    apa: str = Field(max_length=10_000)
    ieee: str = Field(max_length=10_000)
    arxiv_id: str | None = Field(default=None, max_length=64)
    project_id: int | None = None


class CitationSchema(BaseModel):
    id: int
    title: str
    apa: str
    ieee: str
    arxiv_id: str | None
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("", response_model=list[CitationSchema])
@router.get("/", response_model=list[CitationSchema], include_in_schema=False)
async def list_citations(project_id: int | None = None, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    q = select(Citation).where(Citation.user_id == user.id).order_by(Citation.created_at.desc())
    if project_id is not None:
        q = q.where(Citation.project_id == project_id)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=CitationSchema, status_code=201)
@router.post("/", response_model=CitationSchema, status_code=201, include_in_schema=False)
async def create_citation(data: CitationCreate, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    await proyecto_propio(db, data.project_id, user)
    citation = Citation(**data.model_dump(), user_id=user.id)
    db.add(citation)
    await db.commit()
    await db.refresh(citation)
    return citation


@router.delete("/{citation_id}", status_code=204)
@router.delete("/{citation_id}/", status_code=204, include_in_schema=False)
async def delete_citation(citation_id: Id, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    result = await db.execute(select(Citation).where(Citation.id == citation_id, Citation.user_id == user.id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    await db.execute(delete(Citation).where(Citation.id == citation_id, Citation.user_id == user.id))
    await db.commit()


@router.delete("", status_code=204)
@router.delete("/", status_code=204, include_in_schema=False)
async def clear_citations(project_id: int | None = None, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    q = delete(Citation).where(Citation.user_id == user.id)
    if project_id is not None:
        q = q.where(Citation.project_id == project_id)
    await db.execute(q)
    await db.commit()
