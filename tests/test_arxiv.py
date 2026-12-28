import httpx
from backend.routers import arxiv, verify


def test_busqueda_por_el_servidor(admin, cliente, monkeypatch):
    vistos = []
    original = httpx.AsyncClient

    def responder(peticion):
        vistos.append(peticion.url)
        return httpx.Response(200, content=b"<feed/>")

    monkeypatch.setattr(arxiv.httpx, "AsyncClient",
                        lambda **kw: original(transport=httpx.MockTransport(responder), **kw))
    r = admin.get("/api/arxiv", params={"q": "redes & grafos", "cat": "cs.AI"})
    assert r.content == b"<feed/>"
    assert vistos[0].params["search_query"] == "(all:redes AND all:grafos) AND cat:cs.AI"
    assert admin.get("/api/arxiv", params={"q": "x", "cat": "a b"}).status_code == 422


def test_busqueda_en_crossref(admin, monkeypatch):
    original = httpx.AsyncClient
    item = {"title": ["Un estudio"], "DOI": "10.1234/x", "author": [{"family": "Ruiz"}],
            "issued": {"date-parts": [[2025]]}, "abstract": "<jats:p>Texto  breve</jats:p>"}
    monkeypatch.setattr(verify.httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(
        lambda peticion: httpx.Response(200, json={"message": {"items": [item, {"title": []}]}})), **kw))
    assert admin.get("/api/verify/buscar", params={"q": "tema"}).json() == [
        {"titulo": "Un estudio", "autores": ["Ruiz"], "anio": 2025, "uri": "https://doi.org/10.1234/x",
         "donde": "", "resumen": "Texto breve"}]
