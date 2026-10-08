from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from backend.config import get_settings
from backend.db.database import create_tables
from backend.routers import sessions, citations, config as config_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await create_tables()
    except Exception as e:
        print(f"⚠️ Advertencia al verificar base de datos al inicio: {e}")
    yield


app = FastAPI(
    title="Investigar.ai API",
    version="1.0.0",
    description="Backend — FastAPI + PostgreSQL",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
origins = settings.origins
is_wildcard = "*" in origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=not is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── ROUTERS ───────────────────────────────────────────────────────────────────
app.include_router(sessions.router)
app.include_router(citations.router)
app.include_router(config_router.router)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


# ── FRONTEND ESTÁTICO ─────────────────────────────────────────────────────────
frontend_path = (Path(__file__).parent / "frontend").resolve()
if frontend_path.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_path)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_frontend():
        return FileResponse(str(frontend_path / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        # No interceptar endpoints de API ni docs
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json", "health", "config"):
            raise HTTPException(status_code=404, detail="Ruta de API no encontrada")

        file = (frontend_path / full_path).resolve()
        # Seguridad: evitar Path Traversal fuera de frontend/
        if file.is_relative_to(frontend_path) and file.exists() and file.is_file():
            return FileResponse(str(file))

        return FileResponse(str(frontend_path / "index.html"))
