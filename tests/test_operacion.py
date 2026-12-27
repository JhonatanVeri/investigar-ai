import json
import sys
from pathlib import Path

import httpx
from backend.auth import crear_admin_inicial
from backend.config import Settings, get_settings
from backend.db.database import AsyncSessionLocal, Base, engine
from backend.routers import llm
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import respaldo  # noqa: E402
import restaurar  # noqa: E402

GROQ = {"model": "openai/gpt-oss-20b"}


def test_limite_diario(admin, usuario, monkeypatch):
    original = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: original(
        transport=httpx.MockTransport(lambda p: httpx.Response(200, json={})), **kw))
    monkeypatch.setattr(get_settings(), "daily_limit", 2)
    assert [usuario.post("/api/llm/groq", json=GROQ).status_code for _ in range(3)] == [200, 200, 429]
    assert [admin.post("/api/llm/groq", json=GROQ).status_code for _ in range(3)] == [200, 200, 200]
    assert admin.get("/api/admin/usuarios").json()[1]["consultas_hoy"] == 3


def test_copia_y_restauracion(admin, tmp_path):
    p = admin.post("/api/projects", json={"name": "Tesis"}).json()["id"]
    s = admin.post("/api/sessions", json={"title": "conservar", "project_id": p}).json()["id"]
    admin.post(f"/api/sessions/{s}/messages", json={"role": "user", "content": "áéí"})

    datos = admin.portal.call(respaldo.volcar)
    for _ in range(3):
        archivo = respaldo.guardar(datos, tmp_path, conservar=1)
    assert list(tmp_path.glob("*.json")) == [archivo]

    async def vaciar():
        async with engine.begin() as c:
            await c.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} RESTART IDENTITY CASCADE"))

    admin.portal.call(vaciar)
    admin.portal.call(restaurar.restaurar, json.loads(archivo.read_text(encoding="utf-8")))
    assert "messages" not in admin.get("/api/sessions").json()[0]
    assert admin.get(f"/api/sessions/{s}/messages").json()[0]["content"] == "áéí"
    assert admin.post("/api/sessions", json={}).json()["id"] == s + 1


def test_cuenta_inicial_y_registro_cerrado_en_servidor(cliente, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_registration", False)
    datos = {"usuario": "x1y", "clave": "clave-larga-123"}
    assert cliente().post("/api/auth/registro", json=datos).status_code == 403

    monkeypatch.setattr(get_settings(), "admin_user", "Jefa")
    monkeypatch.setattr(get_settings(), "admin_password", "clave-larga-123")

    async def crear():
        async with AsyncSessionLocal() as db:
            await crear_admin_inicial(db)

    c = cliente()
    c.portal.call(crear)
    assert c.post("/api/auth/login", json={"usuario": "jefa", "clave": "clave-larga-123"}).status_code == 200
    assert c.get("/api/auth/estado").json()["admin"]


def test_direccion_de_base_de_los_proveedores():
    s = Settings(database_url="postgres://u:p@h/db", _env_file=None)
    assert s.database_url == "postgresql+asyncpg://u:p@h/db"


def test_copia_de_una_base_sin_actualizar(admin):
    admin.post("/api/citations", json={"title": "vieja", "apa": "a", "ieee": "b"})

    async def quitar(sentencia):
        async with engine.begin() as c:
            await c.execute(text(sentencia))

    admin.portal.call(quitar, "ALTER TABLE citations DROP COLUMN project_id")
    try:
        fila = admin.portal.call(respaldo.volcar)["citations"][0]
        assert fila["title"] == "vieja" and "project_id" not in fila
    finally:
        admin.portal.call(quitar, "ALTER TABLE citations ADD COLUMN project_id INTEGER "
                                  "REFERENCES projects(id) ON DELETE SET NULL")


def test_las_fuentes_se_guardan(admin):
    s = admin.post("/api/sessions", json={}).json()["id"]
    url = f"/api/sessions/{s}/messages"
    fuente = {"uri": "https://ejemplo.org", "title": "Ejemplo"}
    assert admin.post(url, json={"role": "assistant", "content": "x", "sources": [fuente]}).status_code == 201
    mala = {"role": "assistant", "content": "x", "sources": [{"uri": "javascript:alert(1)"}]}
    assert admin.post(url, json=mala).status_code == 422
    assert admin.get(url).json()[0]["sources"] == [fuente]


def test_las_claves_de_ejemplo_no_cuentan():
    s = Settings(database_url="postgres://u:p@h/db", gemini_api_key="AIzaSy_TU_CLAVE_AQUI", _env_file=None)
    assert s.gemini_api_key == ""
