import io

from backend import ia
from backend.routers import documents
from pypdf import PdfWriter


def _subir(c, nombre, datos):
    return c.post("/api/documents", files={"file": (nombre, datos)})


def _escaneo(paginas=1):
    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(200, 200)
    salida = io.BytesIO()
    w.write(salida)
    return salida.getvalue()


def test_busqueda_por_significado(admin, monkeypatch):
    llamadas = []

    async def vectores(textos, tarea):
        llamadas.append(tarea)
        return [[1.0, 0.0] if ("carmesí" in t or "rojo" in t) else [0.0, 1.0] for t in textos]

    monkeypatch.setattr(ia, "vectores", vectores)
    monkeypatch.setattr(documents, "PRESUPUESTO", 1500)
    monkeypatch.setattr(documents.elegir, "__defaults__", (1500, None))
    texto = ("relleno " * 150 + ".\n") * 6 + "El automóvil es de tono carmesí."
    d = _subir(admin, "a.txt", texto.encode()).json()["id"]
    pedido = {"ids": [d], "pregunta": "coche rojo"}
    assert "carmesí" in admin.post("/api/documents/context", json=pedido).json()["contexto"]
    admin.post("/api/documents/context", json=pedido)
    assert llamadas.count("RETRIEVAL_DOCUMENT") == 1  # se guardan


def test_sin_gemini_busca_por_palabras(admin, monkeypatch):
    async def falla(textos, tarea):
        raise ia.ErrorIA("sin cuota")

    monkeypatch.setattr(ia, "vectores", falla)
    texto = ("relleno " * 150 + ".\n") * 30 + "La cuantización reduce memoria."
    d = _subir(admin, "a.txt", texto.encode()).json()["id"]
    r = admin.post("/api/documents/context", json={"ids": [d], "pregunta": "cuantización"})
    assert r.status_code == 200 and "cuantización" in r.json()["contexto"]


def test_abrir_la_fuente_citada(admin, usuario):
    _subir(admin, "informe.txt", b"contenido citado")
    r = admin.get("/api/documents/pagina", params={"nombre": "informe.txt", "pagina": 1})
    assert r.json()["text"] == "contenido citado"
    assert admin.get("/api/documents/pagina", params={"nombre": "informe.txt", "pagina": 2}).status_code == 404
    assert usuario.get("/api/documents/pagina", params={"nombre": "informe.txt"}).status_code == 404


def test_ocr_de_pdf_escaneado(admin, monkeypatch):
    async def ocr(pdf):
        return ["texto transcrito"]

    monkeypatch.setattr(ia, "ocr", ocr)
    assert _subir(admin, "scan.pdf", _escaneo()).json()["words"] == 2
    assert _subir(admin, "largo.pdf", _escaneo(31)).status_code == 413
    assert _subir(admin, "vacio.txt", b"  ").status_code == 422
