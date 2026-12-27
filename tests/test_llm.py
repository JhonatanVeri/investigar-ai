import json

import httpx
from backend.routers import llm


def _proveedor(monkeypatch, responder):
    original = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient",
                        lambda **kw: original(transport=httpx.MockTransport(responder), **kw))


def test_la_clave_la_pone_el_servidor(admin, monkeypatch):
    vistos = []

    def responder(peticion):
        vistos.append(peticion)
        return httpx.Response(200, json={"ok": True})

    _proveedor(monkeypatch, responder)
    assert admin.post("/api/llm/gemini/gemini-flash-latest", json={}).json() == {"ok": True}
    assert vistos[0].headers["x-goog-api-key"] == "clave-falsa"
    assert "clave-falsa" not in str(vistos[0].url)
    assert "clave-falsa" not in admin.get("/config").text


def test_respuesta_por_partes(admin, monkeypatch):
    flujo = b'data: {"a": 1}\n\ndata: {"a": 2}\n\n'

    def responder(peticion):
        assert "streamGenerateContent" in str(peticion.url)
        return httpx.Response(200, content=flujo, headers={"content-type": "text/event-stream"})

    _proveedor(monkeypatch, responder)
    r = admin.post("/api/llm/gemini/gemini-flash-latest?stream=true", json={})
    assert r.content == flujo
    assert r.headers["content-type"].startswith("text/event-stream")


def test_error_del_proveedor_no_se_transmite_como_exito(admin, monkeypatch):
    _proveedor(monkeypatch, lambda p: httpx.Response(503, json={"error": {"message": "saturado"}}))
    r = admin.post("/api/llm/groq", json={"model": "openai/gpt-oss-20b", "stream": True})
    assert r.status_code == 503 and r.json()["error"]["message"] == "saturado"


def test_el_intermediario_solo_reenvia_lo_permitido(admin, monkeypatch):
    vistos = []
    _proveedor(monkeypatch, lambda p: vistos.append(json.loads(p.content)) or httpx.Response(200, json={}))
    assert admin.post("/api/llm/groq", json={"model": "otro"}).status_code == 400
    admin.post("/api/llm/groq", json={"model": "openai/gpt-oss-20b", "max_tokens": 999999, "tools": [1]})
    assert vistos[0]["max_tokens"] == 8192 and "tools" not in vistos[0]
    admin.post("/api/llm/gemini/gemini-flash-latest",
               json={"tools": [{"code_execution": {}}], "cachedContent": "x", "generationConfig": {"maxOutputTokens": 10**9}})
    assert vistos[1] == {"tools": [{"google_search": {}}], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 8192}}


def test_un_fallo_del_proveedor_no_gasta_cuota(admin, usuario, monkeypatch):
    _proveedor(monkeypatch, lambda p: httpx.Response(503, json={"error": {}}))
    usuario.post("/api/llm/groq", json={"model": "openai/gpt-oss-20b"})
    usuario.post("/api/llm/groq", json={"model": "otro"})
    assert admin.get("/api/admin/usuarios").json()[1]["consultas_hoy"] == 0
