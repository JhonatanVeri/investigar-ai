"""Lee PDF/Word/TXT y genera documentos Word con formato APA 7."""
import asyncio
import io
import re
import unicodedata
import zipfile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from pypdf import PdfReader

router = APIRouter(prefix="/api/docs", tags=["docs"])
MAX_BYTES = 10 * 1024 * 1024
MAX_XML, MAX_EXPANDIDO, MAX_PAGINAS = 20 * 1024 * 1024, 100 * 1024 * 1024, 500


def _revisar_docx(datos: bytes):
    """Un .docx es un zip: se comprueba cuánto ocupa antes de abrirlo."""
    partes = zipfile.ZipFile(io.BytesIO(datos)).infolist()
    xml = sum(p.file_size for p in partes if p.filename.endswith((".xml", ".rels")))
    if xml > MAX_XML or sum(p.file_size for p in partes) > MAX_EXPANDIDO:
        raise HTTPException(413, "El documento es demasiado grande al descomprimirlo")
XML_INVALIDO = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _texto_docx(doc) -> str:
    """Párrafos y tablas en su orden, más encabezados y pies de página."""
    def bloques(contenedor):
        for b in contenedor.iter_inner_content():
            if isinstance(b, Paragraph):
                yield b.text
                continue
            for fila in b.rows:
                # una celda combinada aparece repetida
                celdas = [c.text for i, c in enumerate(fila.cells) if not i or c._tc is not fila.cells[i - 1]._tc]
                yield " | ".join(celdas)

    margenes = [t for s in doc.sections for parte in (s.header, s.footer)
                if not parte.is_linked_to_previous for t in bloques(parte)]
    return "\n\n".join(t for t in [*bloques(doc), *margenes] if t.strip(" |\n\t"))


class SinTexto(HTTPException):
    def __init__(self):
        super().__init__(422, "El archivo no tiene texto; si es un escaneo, necesita OCR")


async def leer_paginas(file: UploadFile) -> list[str]:
    """Texto de un PDF (una entrada por página), DOCX o TXT (una sola)."""
    datos = await file.read(MAX_BYTES + 1)
    if len(datos) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera 10 MB")
    # leer un PDF grande es lento: se hace en otro hilo para no detener a los demás
    return await asyncio.to_thread(_extraer, (file.filename or "").lower(), datos)


def _extraer(nombre: str, datos: bytes) -> list[str]:
    try:
        if nombre.endswith(".pdf"):
            lector = PdfReader(io.BytesIO(datos))
            if len(lector.pages) > MAX_PAGINAS:
                raise HTTPException(413, f"El PDF supera {MAX_PAGINAS} páginas")
            # un salto simple dentro del PDF es solo fin de renglón
            paginas = [re.sub(r"(?<![.:!?])\n", " ", p.extract_text() or "") for p in lector.pages]
        elif nombre.endswith(".docx"):
            _revisar_docx(datos)
            paginas = [_texto_docx(Document(io.BytesIO(datos)))]
        elif nombre.endswith(".txt"):
            try:
                paginas = [datos.decode("utf-8-sig")]
            except UnicodeDecodeError:  # TXT guardado en Windows
                paginas = [datos.decode("cp1252", errors="replace")]
        else:
            raise HTTPException(415, "Usa un archivo PDF, DOCX o TXT")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(422, "No se pudo leer el archivo (¿dañado o con contraseña?)") from e
    paginas = [p.replace("\x00", "") for p in paginas]  # PostgreSQL no admite el byte nulo
    if not any(p.strip() for p in paginas):
        raise SinTexto()
    return paginas


def paginas_vacias(paginas: list[str]) -> list[int]:
    """Páginas sin texto (normalmente escaneadas) dentro de un PDF que sí tiene texto."""
    return [n for n, p in enumerate(paginas, 1) if not p.strip()]


@router.post("/extract")
async def extract(file: UploadFile = File(...)):
    paginas = await leer_paginas(file)
    return {"texto": "\n\n".join(paginas).strip(), "paginas_sin_texto": paginas_vacias(paginas)}


class ExportRequest(BaseModel):
    markdown: str = Field(default="", max_length=200_000)
    referencias: list[str] = Field(default_factory=list, max_length=200)


def _con_formato(parrafo, texto: str):
    """Aplica **negrita** y *cursiva* de Markdown; los enlaces quedan con su dirección."""
    texto = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", texto).replace("`", "")
    for parte in re.split(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)", texto):
        if parte.startswith("**") and parte.endswith("**") and len(parte) > 4:
            parrafo.add_run(parte[2:-2]).bold = True
        elif parte.startswith("*") and parte.endswith("*") and len(parte) > 2:
            parrafo.add_run(parte[1:-1]).italic = True
        elif parte:
            parrafo.add_run(parte)


def _numerar_paginas(seccion):
    p = seccion.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    campo = OxmlElement("w:fldSimple")
    campo.set(qn("w:instr"), "PAGE")
    p._p.append(campo)


def _agregar_tabla(doc, filas: list[list[str]]):
    tabla = doc.add_table(rows=len(filas), cols=max(map(len, filas)), style="Table Grid")
    for i, fila in enumerate(filas):
        for j, celda in enumerate(fila):
            parrafo = tabla.cell(i, j).paragraphs[0]
            parrafo.paragraph_format.line_spacing = 1
            _con_formato(parrafo, celda)


def _orden_alfabetico(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().casefold()


def construir(markdown: str, referencias: list[str]) -> bytes:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
    _numerar_paginas(sec)

    for nombre in ("Normal", "Heading 1", "Heading 2", "Heading 3", "List Bullet", "List Number"):
        estilo = doc.styles[nombre]
        estilo.font.name, estilo.font.size = "Times New Roman", Pt(12)
        fuentes = estilo.element.get_or_add_rPr().find(qn("w:rFonts"))
        for atributo in list(fuentes.attrib):  # quita la fuente del tema
            del fuentes.attrib[atributo]
        for atributo in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fuentes.set(qn(atributo), "Times New Roman")
        estilo.font.color.rgb = RGBColor(0, 0, 0)
        f = estilo.paragraph_format
        f.line_spacing, f.space_before, f.space_after = 2, Pt(0), Pt(0)

    filas: list[list[str]] = []
    for linea in [*XML_INVALIDO.sub("", markdown).split("\n"), ""]:
        linea = linea.strip()
        if len(linea) > 1 and linea.startswith("|") and linea.endswith("|"):
            if not re.fullmatch(r"[\s:|-]+", linea):  # la fila de guiones no es contenido
                filas.append([c.strip() for c in linea[1:-1].split("|")])
            continue
        if filas:
            _agregar_tabla(doc, filas)
            filas = []
        if not linea or re.fullmatch(r"[-_*]{3,}", linea):
            continue
        if m := re.match(r"(#{1,6})\s+(.*)", linea):
            nivel = min(len(m[1]), 3)
            p = doc.add_heading(m[2].strip("*"), level=nivel)
            if nivel == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif m := re.match(r"[-*•]\s+(.*)", linea):
            _con_formato(doc.add_paragraph(style="List Bullet"), m[1])
        elif m := re.match(r"(\d{1,2})[.)]\s+(.*)", linea):  # "2020. Fue un año" no es una lista
            # el número se escribe tal cual: cada lista conserva su propia numeración
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.5)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            _con_formato(p, f"{m[1]}. {m[2]}")
        else:
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Inches(0.5)
            _con_formato(p, linea)

    if referencias:
        titulo = doc.add_heading("Referencias", level=1)
        titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if markdown.strip():
            titulo.paragraph_format.page_break_before = True
        for ref in sorted(referencias, key=_orden_alfabetico):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.5)
            p.paragraph_format.first_line_indent = Inches(-0.5)
            _con_formato(p, XML_INVALIDO.sub("", ref))

    salida = io.BytesIO()
    doc.save(salida)
    return salida.getvalue()


@router.post("/export")
async def export(data: ExportRequest):
    if not data.markdown.strip() and not data.referencias:
        raise HTTPException(400, "No hay contenido para exportar")
    return Response(
        await asyncio.to_thread(construir, data.markdown, data.referencias),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="documento.docx"'},
    )
