from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from backend.db.database import get_db
from backend.models import Citation

router = APIRouter(prefix="/api/citations", tags=["citations"])


class CitationCreate(BaseModel):
    title: str
    apa: str
    ieee: str
    arxiv_id: str | None = None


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
async def list_citations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Citation).order_by(Citation.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=CitationSchema, status_code=201)
@router.post("/", response_model=CitationSchema, status_code=201, include_in_schema=False)
async def create_citation(data: CitationCreate, db: AsyncSession = Depends(get_db)):
    citation = Citation(**data.model_dump())
    db.add(citation)
    await db.commit()
    await db.refresh(citation)
    return citation


@router.delete("/{citation_id}", status_code=204)
@router.delete("/{citation_id}/", status_code=204, include_in_schema=False)
async def delete_citation(citation_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Citation).where(Citation.id == citation_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    await db.execute(delete(Citation).where(Citation.id == citation_id))
    await db.commit()


@router.delete("", status_code=204)
@router.delete("/", status_code=204, include_in_schema=False)
async def clear_citations(db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Citation))
    await db.commit()
