"""Biblioteca de documentos y selección de fragmentos para preguntar sobre varios a la vez."""
import math
from collections import Counter

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import usuario_actual
from backend.db.database import get_db
from backend.models import Document, User
from backend.routers.docs import leer_paginas
from backend.routers.projects import proyecto_propio
from backend.routers.verify import _palabras

router = APIRouter(prefix="/api/documents", tags=["documents"])
MAX_DOCUMENTOS, MAX_TEXTO = 50, 2_000_000
PRESUPUESTO, TROZO = 24_000, 1_200  # caracteres que se envían al modelo


def _resumen(d: Document) -> dict:
    return {"id": d.id, "name": d.name, "words": d.words, "project_id": d.project_id}


@router.get("")
async def listar(project_id: int | None = None, db: AsyncSession = Depends(get_db),
                 user: User = Depends(usuario_actual)):
    q = select(Document).where(Document.user_id == user.id).order_by(Document.id)
    if project_id is not None:
        q = q.where(Document.project_id == project_id)
    return [_resumen(d) for d in await db.scalars(q)]


@router.post("", status_code=201)
async def subir(file: UploadFile = File(...), project_id: int | None = Form(None),
                db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    await proyecto_propio(db, project_id, user)
    total = await db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id))
    if total >= MAX_DOCUMENTOS:
        raise HTTPException(409, f"Máximo {MAX_DOCUMENTOS} documentos; elimina alguno")
    paginas = await leer_paginas(file)
    if sum(len(p) for p in paginas) > MAX_TEXTO:
        raise HTTPException(413, "El documento tiene demasiado texto")
    documento = Document(user_id=user.id, project_id=project_id, name=(file.filename or "documento")[:200],
                         pages=paginas, words=sum(len(p.split()) for p in paginas))
    db.add(documento)
    await db.commit()
    return _resumen(documento)


@router.delete("/{document_id}", status_code=204)
async def borrar(document_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(usuario_actual)):
    documento = await db.scalar(select(Document).where(Document.id == document_id, Document.user_id == user.id))
    if not documento:
        raise HTTPException(404, "Documento no encontrado")
    await db.delete(documento)
    await db.commit()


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


def elegir(fragmentos: list[dict], pregunta: str, presupuesto: int = PRESUPUESTO) -> list[dict]:
    """Todo si cabe; si no, lo más parecido a la pregunta, con al menos un trozo por documento."""
    largo = lambda f: len(f["texto"]) + len(f["etiqueta"]) + 2
    if sum(map(largo, fragmentos)) <= presupuesto:
        return fragmentos
    buscadas = {p for p in _palabras(pregunta) if len(p) > 2}
    conteos = [Counter(_palabras(f["texto"])) for f in fragmentos]
    rareza = {p: math.log(1 + len(fragmentos) / (1 + sum(p in c for c in conteos))) for p in buscadas}
    puntos = [sum(rareza[p] * c[p] / (c[p] + 1.5) for p in buscadas) for c in conteos]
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


@router.post("/context")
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
    elegidos = elegir(todos, data.pregunta)
    return {"contexto": "\n\n".join(f"{f['etiqueta']}\n{f['texto']}" for f in elegidos),
            "completo": len(elegidos) == len(todos)}
