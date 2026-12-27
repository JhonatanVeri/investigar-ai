import httpx
from backend.routers import arxiv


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
