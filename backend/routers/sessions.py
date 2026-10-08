from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.database import get_db
from backend.models import Session, Message

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Schemas ──────────────────────────────────────────────────────────────────

class MessageIn(BaseModel):
    role: str
    content: str
    provider: str = "gemini"


class SessionCreate(BaseModel):
    tab: str = "chat"
    title: str = "Nueva conversación"


class SessionUpdate(BaseModel):
    title: str | None = None


class MessageSchema(BaseModel):
    id: int
    role: str
    content: str
    provider: str
    created_at: datetime

    class Config:
        from_attributes = True


class SessionSchema(BaseModel):
    id: int
    tab: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageSchema] = []

    class Config:
        from_attributes = True


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("", response_model=list[SessionSchema])
@router.get("/", response_model=list[SessionSchema], include_in_schema=False)
async def list_sessions(tab: str | None = None, db: AsyncSession = Depends(get_db)):
    q = select(Session).options(selectinload(Session.messages)).order_by(Session.updated_at.desc())
    if tab:
        q = q.where(Session.tab == tab)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=SessionSchema, status_code=201)
@router.post("/", response_model=SessionSchema, status_code=201, include_in_schema=False)
async def create_session(data: SessionCreate, db: AsyncSession = Depends(get_db)):
    session = Session(tab=data.tab, title=data.title)
    db.add(session)
    await db.commit()
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session.id)
    )
    return result.scalar_one()


@router.get("/{session_id}", response_model=SessionSchema)
@router.get("/{session_id}/", response_model=SessionSchema, include_in_schema=False)
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return session


@router.patch("/{session_id}", response_model=SessionSchema)
@router.patch("/{session_id}/", response_model=SessionSchema, include_in_schema=False)
async def update_session(session_id: int, data: SessionUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    if data.title is not None:
        session.title = data.title
    session.updated_at = utcnow()
    await db.commit()
    result = await db.execute(
        select(Session).options(selectinload(Session.messages)).where(Session.id == session_id)
    )
    return result.scalar_one()


@router.delete("/{session_id}", status_code=204)
@router.delete("/{session_id}/", status_code=204, include_in_schema=False)
async def delete_session(session_id: int, db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Session).where(Session.id == session_id))
    await db.commit()


@router.post("/{session_id}/messages", response_model=MessageSchema, status_code=201)
@router.post("/{session_id}/messages/", response_model=MessageSchema, status_code=201, include_in_schema=False)
async def add_message(session_id: int, data: MessageIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Session).where(Session.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    msg = Message(session_id=session_id, role=data.role, content=data.content, provider=data.provider)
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
async def get_messages(session_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return result.scalars().all()
