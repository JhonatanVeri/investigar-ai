import pytest
from conftest import CLAVE


@pytest.mark.parametrize("ruta", ["/api/sessions", "/api/citations", "/config", "/api/admin/usuarios"])
def test_sin_sesion_no_se_entra(cliente, ruta):
    assert cliente().get(ruta).status_code == 401


def test_la_primera_cuenta_solo_desde_el_equipo(cliente):
    datos = {"usuario": "intruso", "clave": CLAVE}
    assert cliente("192.168.1.9").post("/api/auth/registro", json=datos).status_code == 403


def test_el_registro_se_cierra(admin, cliente):
    assert cliente().post("/api/auth/registro", json={"usuario": "otro", "clave": CLAVE}).status_code == 403


def test_bloqueo_por_intentos(admin, cliente):
    c = cliente("10.0.0.9")
    codigos = [c.post("/api/auth/login", json={"usuario": "ana", "clave": "incorrecta-123"}).status_code
               for _ in range(6)]
    assert codigos == [401] * 5 + [429]


def test_cambiar_clave_cierra_las_otras_sesiones(admin, cliente):
    otra = cliente("10.0.0.3")
    otra.post("/api/auth/login", json={"usuario": "ana", "clave": CLAVE})
    r = admin.post("/api/auth/clave", json={"actual": CLAVE, "nueva": "nueva-clave-123"})
    assert r.status_code == 200
    assert admin.get("/api/sessions").status_code == 200
    assert otra.get("/api/sessions").status_code == 401


def test_dominio_y_origen_ajenos(admin):
    assert admin.get("/api/sessions", headers={"host": "malo.example"}).status_code == 400
    assert admin.delete("/api/citations", headers={"origin": "http://malo.example"}).status_code == 403


def test_registro_detras_de_docker(cliente, monkeypatch):
    from backend.config import get_settings
    from backend.routers import auth

    monkeypatch.setattr(auth, "LOCALES", set())  # como si llegara desde la red de Docker
    datos = {"usuario": "ana", "clave": "clave-de-prueba-1"}
    c = cliente()
    assert c.post("/api/auth/registro", json=datos).status_code == 403
    monkeypatch.setattr(get_settings(), "local_proxy", True)
    assert c.post("/api/auth/registro", json=datos).status_code == 200


def test_adoptar_el_historial_conserva_las_fechas(cliente):
    from datetime import datetime, timezone

    from sqlalchemy import select

    from backend.db.database import AsyncSessionLocal
    from backend.models import Session

    antes = datetime(2025, 3, 1, 12, tzinfo=timezone.utc)

    async def sembrar():
        async with AsyncSessionLocal() as db:
            db.add(Session(title="vieja", updated_at=antes))
            await db.commit()

    async def fecha():
        async with AsyncSessionLocal() as db:
            return await db.scalar(select(Session.updated_at))

    c = cliente()
    c.portal.call(sembrar)
    assert c.post("/api/auth/registro", json={"usuario": "ana", "clave": "clave-de-prueba-1"}).status_code == 200
    assert c.portal.call(fecha) == antes


def test_una_direccion_no_puede_probar_muchos_usuarios(admin, cliente):
    c = cliente("10.9.9.9")
    codigos = [c.post("/api/auth/login", json={"usuario": f"u{i}xx", "clave": "mala-clave-1"}).status_code for i in range(21)]
    assert codigos[:20] == [401] * 20 and codigos[20] == 429
