from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.database import get_db
from backend.auth import usuario_actual
from backend.models import Session, Message, User
from backend.routers.projects import proyecto_propio
from backend.tipos import Id

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Schemas ──────────────────────────────────────────────────────────────────

class Fuente(BaseModel):
    uri: str = Field(max_length=2000, pattern=r"^https?://")
    title: str = Field(default="", max_length=500)


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=200_000)
    provider: Literal["gemini", "groq"] = "gemini"
    sources: list[Fuente] = Field(default_factory=list, max_length=40)


class SessionCreate(BaseModel):
    tab: Literal["chat", "agente", "hipotesis", "redactar", "documentos"] = "chat"
    title: str = Field(default="Nueva conversación", max_length=256)
    project_id: int | None = None


class SessionUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=256)
    project_id: int | None = None


class MessageSchema(BaseModel):
    id: int
    role: str
    content: str
    provider: str
    sources: list[Fuente] = []
    created_at: datetime

    @field_validator("sources", mode="before")
    @classmethod
    def _sin_fuentes(cls, v):  # los mensajes anteriores a esta columna
        return v or []

    class Config:
        from_attributes = True


class SessionSummary(BaseModel):
    id: int
    project_id: int | None = None
    tab: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SessionSchema(SessionSummary):
    messages: list[MessageSchema] = []


# ── Endpoints ─────────────────────────────────────────────────────────────────

# La lista no lleva mensajes: con muchas conversaciones pesaba decenas de MB. Se piden al abrir cada una.
@router.get("", response_model=list[SessionSummary])
@router.get("/", response_model=list[SessionSummary], include_in_schema=False)
async def list_sessions(tab: str | None = None, project_id: int | None = None, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    q = select(Session).where(Session.user_id == user.id).order_by(Session.updated_at.desc())
    if tab:
        q = q.where(Session.tab == tab)
    if project_id is not None:
        q = q.where(Session.project_id == project_id)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=SessionSchema, status_code=201)
@router.post("/", response_model=SessionSchema, status_code=201, include_in_schema=False)
async def create_session(data: SessionCreate, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    await proyecto_propio(db, data.project_id, user)
    session = Session(tab=data.tab, title=data.title, user_id=user.id, project_id=data.project_id)
    db.add(session)
    await db.commit()
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session.id)
    )
    return result.scalar_one()


@router.get("/{session_id}", response_model=SessionSchema)
@router.get("/{session_id}/", response_model=SessionSchema, include_in_schema=False)
async def get_session(session_id: Id, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id, Session.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return session


@router.patch("/{session_id}", response_model=SessionSchema)
@router.patch("/{session_id}/", response_model=SessionSchema, include_in_schema=False)
async def update_session(session_id: Id, data: SessionUpdate, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id, Session.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    if data.title is not None:
        session.title = data.title
    if "project_id" in data.model_fields_set:  # null la saca del proyecto
        await proyecto_propio(db, data.project_id, user)
        session.project_id = data.project_id
    session.updated_at = utcnow()
    await db.commit()
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id)
    )
    return result.scalar_one()


@router.delete("/{session_id}", status_code=204)
@router.delete("/{session_id}/", status_code=204, include_in_schema=False)
async def delete_session(session_id: Id, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    borradas = await db.execute(delete(Session).where(Session.id == session_id, Session.user_id == user.id))
    if not borradas.rowcount:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    await db.commit()


@router.post("/{session_id}/messages", response_model=MessageSchema, status_code=201)
@router.post("/{session_id}/messages/", response_model=MessageSchema, status_code=201, include_in_schema=False)
async def add_message(session_id: Id, data: MessageIn, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    result = await db.execute(select(Session).where(Session.id == session_id, Session.user_id == user.id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    msg = Message(session_id=session_id, role=data.role, content=data.content, provider=data.provider,
                  sources=[f.model_dump() for f in data.sources])
    db.add(msg)
    # bump session.updated_at
    await db.execute(
        Session.__table__.update().where(Session.id == session_id).values(updated_at=utcnow())
    )
    await db.commit()
    await db.refresh(msg)
    return msg


@router.get("/{session_id}/messages", response_model=list[MessageSchema])
@router.get("/{session_id}/messages/", response_model=list[MessageSchema], include_in_schema=False)
async def get_messages(session_id: Id, db: AsyncSession = Depends(get_db),
                  user: User = Depends(usuario_actual)):
    if not await db.scalar(select(Session.id).where(Session.id == session_id, Session.user_id == user.id)):
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    result = await db.execute(
        select(Message).join(Session).where(Message.session_id == session_id, Session.user_id == user.id).order_by(Message.id)
    )
    return result.scalars().all()
