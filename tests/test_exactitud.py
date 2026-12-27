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
