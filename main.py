import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import crear_admin_inicial, usuario_actual
from backend.config import get_settings
from backend.db.database import AsyncSessionLocal, create_tables, get_db
from backend.routers import sessions, admin, arxiv, auth, citations, documents, projects, docs, llm, verify, config as config_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # la base puede tardar en aceptar conexiones; si no responde, el arranque falla a la vista
    for intento in range(5):
        try:
            await create_tables()
            break
        except Exception:
            if intento == 4:
                raise
            await asyncio.sleep(2)
    async with AsyncSessionLocal() as db:
        await crear_admin_inicial(db)
    yield


app = FastAPI(
    title="Investigar.ai API",
    version="1.0.0",
    description="Backend — FastAPI + PostgreSQL",
    lifespan=lifespan,
    docs_url="/docs" if settings.expose_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.expose_docs else None,
)

# ── SEGURIDAD ─────────────────────────────────────────────────────────────────
MAX_CUERPO = 25 * 1024 * 1024
CABECERAS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    # 'unsafe-inline' hace falta por los onclick del HTML
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; connect-src 'self'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
}


@app.middleware("http")
async def proteger(request, call_next):
    largo = request.headers.get("content-length", "")
    if request.method in ("POST", "PATCH", "PUT") and not largo.isdigit():
        return JSONResponse({"detail": "Falta Content-Length"}, status_code=411)
    if largo.isdigit() and int(largo) > MAX_CUERPO:
        return JSONResponse({"detail": "Petición demasiado grande"}, status_code=413)
    respuesta = await call_next(request)
    respuesta.headers.update(CABECERAS)
    if settings.cookie_secure:  # solo con HTTPS
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
    return respuesta


@app.exception_handler(Exception)
async def error_no_previsto(request, exc):
    logging.getLogger("investigar").error("Error en %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse({"detail": "Error interno. Intenta de nuevo."}, status_code=500, headers=CABECERAS)


# Rechaza nombres de dominio ajenos (evita DNS rebinding)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.hosts)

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
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(arxiv.router, dependencies=[Depends(usuario_actual)])
app.include_router(projects.router)
app.include_router(documents.router)
app.include_router(config_router.router, dependencies=[Depends(usuario_actual)])
app.include_router(llm.router)
app.include_router(verify.router, dependencies=[Depends(usuario_actual)])
app.include_router(docs.router, dependencies=[Depends(usuario_actual)])


@app.get("/health", tags=["health"])
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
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
