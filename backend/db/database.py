from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase
from backend.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=settings.sql_echo,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


async def create_tables():
    async with engine.begin() as conn:
        from backend import models  # noqa: F401 — register all models
        await conn.run_sync(Base.metadata.create_all)
        # create_all no agrega columnas a tablas que ya existían
        for tabla in ("sessions", "citations"):
            await conn.execute(text(
                f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS user_id INTEGER "
                "REFERENCES users(id) ON DELETE CASCADE"))
        for tabla in ("sessions", "citations"):
            await conn.execute(text(
                f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS project_id INTEGER "
                "REFERENCES projects(id) ON DELETE SET NULL"))
        await conn.execute(text(
            "ALTER TABLE projects ADD COLUMN IF NOT EXISTS instructions TEXT NOT NULL DEFAULT ''"))
        await conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS vectors JSON"))
        await conn.execute(text("ALTER TABLE messages ADD COLUMN IF NOT EXISTS sources JSON"))
        for columna in ("is_admin BOOLEAN NOT NULL DEFAULT FALSE",
                        "active BOOLEAN NOT NULL DEFAULT TRUE",
                        "last_login TIMESTAMPTZ",
                        "session_version INTEGER NOT NULL DEFAULT 0",
                        "must_change_password BOOLEAN NOT NULL DEFAULT FALSE"):
            await conn.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {columna}"))
        # create_all tampoco agrega índices a tablas que ya existían
        for tabla, columna in (("messages", "session_id"), ("sessions", "project_id"),
                               ("documents", "project_id"), ("citations", "project_id")):
            await conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{tabla}_{columna} ON {tabla} ({columna})"))
        # si ya había cuentas y ninguna administra, lo es la primera
        await conn.execute(text(
            "UPDATE users SET is_admin = TRUE WHERE id = (SELECT min(id) FROM users) "
            "AND NOT EXISTS (SELECT 1 FROM users WHERE is_admin)"))


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
