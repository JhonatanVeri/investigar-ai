"""Biblioteca de documentos y selección de fragmentos para preguntar sobre varios a la vez."""
import asyncio
import io
import math
from collections import Counter

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pypdf import PdfReader
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend import ia
from backend.auth import usuario_actual
from backend.db.database import get_db
from backend.limite import contar_consulta, limitar
from backend.models import Document, User
from backend.routers.docs import SinTexto, leer_paginas, paginas_vacias
from backend.routers.projects import proyecto_propio
from backend.texto import palabras
from backend.tipos import Id

router = APIRouter(prefix="/api/documents", tags=["documents"])
MAX_DOCUMENTOS, MAX_TEXTO = 50, 2_000_000
PRESUPUESTO, TROZO = 24_000, 1_200  # caracteres que se envían al modelo


def _nombre_libre(nombre: str, usados: set[str]) -> str:
    """Dos archivos con el mismo nombre harían que una cita abriera el documento equivocado."""
    base, punto, extension = nombre.rpartition(".")
    if not punto:
        base, extension = nombre, ""
    nuevo, n = nombre, 1
    while nuevo in usados:
        n += 1
        nuevo = f"{base} ({n}){punto}{extension}"
    return nuevo


def _resumen(d: Document) -> dict:
    return {"id": d.id, "name": d.name, "words": d.words, "project_id": d.project_id}


@router.get("")
async def listar(project_id: int | None = None, db: AsyncSession = Depends(get_db),
                 user: User = Depends(usuario_actual)):
    # sin el texto ni los vectores, que pueden pesar megas
    q = select(Document.id, Document.name, Document.words, Document.project_id)
    q = q.where(Document.user_id == user.id).order_by(Document.id)
    if project_id is not None:
        q = q.where(Document.project_id == project_id)
    return [_resumen(d) for d in await db.execute(q)]


async def _transcribir(file: UploadFile, user: User, db: AsyncSession) -> list[str]:
    """OCR con Gemini para PDF escaneados. Cuenta como una consulta del día."""
    await file.seek(0)
    datos = await file.read()
    if len(PdfReader(io.BytesIO(datos)).pages) > ia.MAX_PAGINAS_OCR:
        raise HTTPException(413, f"Es un escaneo: el OCR admite hasta {ia.MAX_PAGINAS_OCR} páginas")
    await contar_consulta(user, db)
    try:
        paginas = [p.replace("\x00", "") for p in await ia.ocr(datos)]
    except ia.ErrorIA as e:
        raise HTTPException(502, str(e)) from e
    if not any(p.strip() for p in paginas):
        raise SinTexto()
    return paginas


@router.get("/pagina")
async def pagina(nombre: str, pagina: int = 1, db: AsyncSession = Depends(get_db),
                 user: User = Depends(usuario_actual)):
    """El texto citado, para que se pueda comprobar."""
    documento = await db.scalar(select(Document).where(Document.user_id == user.id, Document.name == nombre)
                                .order_by(Document.id.desc()).limit(1))
    if not documento or not 1 <= pagina <= len(documento.pages):
        raise HTTPException(404, "No encuentro esa fuente entre tus documentos")
    return {"name": documento.name, "page": pagina, "total": len(documento.pages), "text": documento.pages[pagina - 1]}


@router.post("", status_code=201)
async def subir(file: UploadFile = File(...), project_id: int | None = Form(None),
                db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    await proyecto_propio(db, project_id, user)
    # subidas simultáneas de la misma persona se cuentan una tras otra
    await db.execute(select(func.pg_advisory_xact_lock(user.id)))
    total = await db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id))
    if total >= MAX_DOCUMENTOS:
        raise HTTPException(409, f"Máximo {MAX_DOCUMENTOS} documentos; elimina alguno")
    try:
        paginas = await leer_paginas(file)
    except SinTexto:
        if not (file.filename or "").lower().endswith(".pdf"):
            raise
        paginas = await _transcribir(file, user, db)
    if sum(len(p) for p in paginas) > MAX_TEXTO:
        raise HTTPException(413, "El documento tiene demasiado texto")
    usados = set(await db.scalars(select(Document.name).where(Document.user_id == user.id)))
    documento = Document(user_id=user.id, project_id=project_id,
                         name=_nombre_libre((file.filename or "documento")[-190:], usados),
                         pages=paginas, words=sum(len(p.split()) for p in paginas))
    db.add(documento)
    await db.commit()
    return {**_resumen(documento), "paginas_sin_texto": paginas_vacias(paginas)}


@router.delete("/{document_id}", status_code=204)
async def borrar(document_id: Id, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    documento = await db.scalar(select(Document).where(Document.id == document_id, Document.user_id == user.id))
    if not documento:
        raise HTTPException(404, "Documento no encontrado")
    await db.delete(documento)
    await db.commit()


def _largo(f: dict) -> int:
    return len(f["texto"]) + len(f["etiqueta"]) + 2


async def _parecido(documentos: list[Document], fragmentos: list[dict], pregunta: str,
                    db: AsyncSession) -> list[float] | None:
    """Similitud de cada fragmento con la pregunta; None si Gemini no está disponible."""
    try:
        for d in documentos:
            propios = [f for f in fragmentos if f["doc"] == d.id]
            if d.vectors is None or len(d.vectors) != len(propios):
                d.vectors = await ia.vectores([f["texto"] for f in propios], "RETRIEVAL_DOCUMENT")
                await db.commit()  # se calculan una sola vez
        consulta = (await ia.vectores([pregunta or "resumen"], "RETRIEVAL_QUERY"))[0]
    except ia.ErrorIA as e:
        print(f"AVISO: busqueda por palabras ({e})")
        return None
    todos = [v for d in documentos for v in d.vectors]
    return [sum(a * b for a, b in zip(v, consulta)) for v in todos]


def _fragmentos(documentos: list[Document]) -> list[dict]:
    salida = []
    for d in documentos:
        es_pdf = d.name.lower().endswith(".pdf")
        for numero, pagina in enumerate(d.pages, 1):
            for i in range(0, len(pagina), TROZO):
                texto = pagina[i:i + TROZO].strip()
                if texto:
                    etiqueta = f"[{d.name}, p. {numero}]" if es_pdf else f"[{d.name}]"
                    salida.append({"doc": d.id, "orden": len(salida), "etiqueta": etiqueta, "texto": texto})
    return salida


def elegir(fragmentos: list[dict], pregunta: str, presupuesto: int = PRESUPUESTO,
           significado: list[float] | None = None) -> list[dict]:
    """Todo si cabe; si no, lo más parecido a la pregunta, con al menos un trozo por documento."""
    largo = _largo
    if sum(map(largo, fragmentos)) <= presupuesto:
        return fragmentos
    buscadas = {p for p in palabras(pregunta) if len(p) > 2}
    conteos = [Counter(palabras(f["texto"])) for f in fragmentos]
    rareza = {p: math.log(1 + len(fragmentos) / (1 + sum(p in c for c in conteos))) for p in buscadas}
    puntos = [sum(rareza[p] * c[p] / (c[p] + 1.5) for p in buscadas) for c in conteos]
    if significado:  # pesa más el significado que las palabras exactas
        bajo, ancho = min(significado), (max(significado) - min(significado)) or 1
        tope = max(puntos) or 1
        puntos = [0.7 * (s - bajo) / ancho + 0.3 * p / tope for s, p in zip(significado, puntos)]
    orden = sorted(range(len(fragmentos)), key=lambda i: (-puntos[i], i))

    mejores = {}
    for i in orden:
        mejores.setdefault(fragmentos[i]["doc"], i)
    elegidos, usado = set(), 0
    for i in list(mejores.values()) + orden:
        if i not in elegidos and usado + largo(fragmentos[i]) <= presupuesto:
            elegidos.add(i)
            usado += largo(fragmentos[i])
    return [fragmentos[i] for i in sorted(elegidos)]


class Consulta(BaseModel):
    ids: list[int] = Field(default=[], max_length=20)
    project_id: int | None = None  # todos los documentos del proyecto
    pregunta: str = Field(max_length=4000)


@router.post("/context", dependencies=[Depends(limitar("contexto", 30))])
async def contexto(data: Consulta, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    q = select(Document).where(Document.user_id == user.id).order_by(Document.id)
    if data.project_id is not None:
        await proyecto_propio(db, data.project_id, user)
        q = q.where(Document.project_id == data.project_id)
    elif data.ids:
        q = q.where(Document.id.in_(data.ids))
    else:
        raise HTTPException(422, "Indica documentos o un proyecto")
    documentos = list(await db.scalars(q))
    if data.project_id is None and len(documentos) != len(set(data.ids)):
        raise HTTPException(404, "Documento no encontrado")
    todos = _fragmentos(documentos)
    significado = None
    if sum(map(_largo, todos)) > PRESUPUESTO:  # si todo cabe no hace falta buscar
        significado = await _parecido(documentos, todos, data.pregunta, db)
    elegidos = await asyncio.to_thread(elegir, todos, data.pregunta, significado=significado)
    return {"contexto": "\n\n".join(f"{f['etiqueta']}\n{f['texto']}" for f in elegidos),
            "completo": len(elegidos) == len(todos)}
