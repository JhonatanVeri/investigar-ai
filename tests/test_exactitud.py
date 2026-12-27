import io

from backend.routers.verify import autores_escritos, comparar
from docx import Document

REGISTRO = {"titulo": "Attention is all you need", "apellido": "Vaswani", "anio": 2017,
            "autores": ["Vaswani", "Shazeer", "Parmar"], "revistas": ["Advances in Neural Information Processing Systems"],
            "volumen": "30", "url": ""}


def test_autores_de_la_referencia():
    assert autores_escritos("Vaswani, A., & Shazeer, N. (2017). Título.") == ["Vaswani", "Shazeer"]
    assert autores_escritos('A. Vaswani and N. Shazeer, "Título," 2017.') == ["Vaswani", "Shazeer"]


def test_referencia_correcta():
    ref = "Vaswani, A., & Shazeer, N. (2017). Attention is all you need. Advances in Neural Information Processing Systems, 30."
    assert comparar(ref, REGISTRO) == ("encontrada", [])


def test_coautores_y_revista_inventados():
    ref = "Vaswani, A., Inventado, B., & Falso, C. (2017). Attention is all you need. Revista Que No Existe, 99(9)."
    estado, difs = comparar(ref, REGISTRO)
    assert estado == "revisar"
    assert "Inventado, Falso" in difs[0] and "Advances" in difs[1] and "30" in difs[2]


def test_word_con_tabla_y_encabezado(admin):
    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "Encabezado del trabajo"
    doc.add_paragraph("Antes de la tabla")
    tabla = doc.add_table(rows=1, cols=2)
    tabla.cell(0, 0).text, tabla.cell(0, 1).text = "Muestra", "384"
    doc.add_paragraph("Después de la tabla")
    salida = io.BytesIO()
    doc.save(salida)
    texto = admin.post("/api/docs/extract", files={"file": ("a.docx", salida.getvalue())}).json()["texto"]
    assert texto.index("Antes") < texto.index("Muestra | 384") < texto.index("Después")
    assert "Encabezado del trabajo" in texto


def test_txt_de_windows(admin):
    datos = "La investigación añadió métodos".encode("cp1252")
    assert admin.post("/api/docs/extract", files={"file": ("a.txt", datos)}).json()["texto"] == "La investigación añadió métodos"


def test_word_con_tablas_listas_y_referencias(admin):
    md = "| A | B |\n|---|---|\n| 1 | 2 |\n\n2020. Fue un año\n\n1. uno\n\nVer [sitio](https://ejemplo.org)"
    r = admin.post("/api/docs/export", json={"markdown": md, "referencias": ["Zeta", "Álvarez", "Beta"]})
    doc = Document(io.BytesIO(r.content))
    textos = [p.text for p in doc.paragraphs]
    assert doc.tables[0].cell(1, 1).text == "2"
    assert "2020. Fue un año" in textos and "1. uno" in textos and "Ver sitio (https://ejemplo.org)" in textos
    assert textos[-3:] == ["Álvarez", "Beta", "Zeta"]


def test_nombres_repetidos(admin):
    subir = lambda t: admin.post("/api/documents", files={"file": ("informe.txt", t)}).json()["name"]
    assert [subir(b"uno"), subir(b"dos")] == ["informe.txt", "informe (2).txt"]


def test_validaciones(admin):
    assert admin.post("/api/projects", json={"name": "   "}).status_code == 422
    assert admin.delete("/api/citations/1766800000000").status_code == 422
    assert admin.post("/api/sessions", json={"tab": "x\"]"}).status_code == 422
    assert admin.delete("/api/sessions/999").status_code == 404


def test_el_doi_no_cuenta_como_nombre_de_revista():
    registro = {**REGISTRO, "revistas": ["Nature"], "volumen": ""}
    ref = "Vaswani, A. (2017). Attention is all you need. Revista Falsa. https://doi.org/10.1038/nature14539"
    assert comparar(ref, registro) == ("revisar", ["la publicación registrada es «Nature»"])
