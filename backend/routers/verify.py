"""Verifica que las referencias de una bibliografía existan (Crossref y arXiv)."""
import asyncio
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.limite import limitar
from backend.texto import palabras

router = APIRouter(prefix="/api/verify", tags=["verify"])

DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
ARXIV = re.compile(r"arxiv(?:\.org/(?:abs|pdf)/|\s*:\s*)([a-z\-]+/\d{7}|\d{4}\.\d{4,5})", re.I)
ATOM = "{http://www.w3.org/2005/Atom}"


class VerifyRequest(BaseModel):
    referencias: list[str] = Field(max_length=30)


_MAYUS = r"A-ZÁÉÍÓÚÑÄËÏÖÜÇ"
_APELLIDO = rf"[{_MAYUS}][\w'’\-]+(?:\s+[{_MAYUS}][\w'’\-]+)*"
_INICIALES = rf"(?:[{_MAYUS}]\.[\s\-]*)+"
_VACIAS = {"the", "of", "on", "in", "and", "for", "de", "la", "el", "en", "revista", "journal", "proceedings",
           "international", "conference", "transactions"}


def autores_escritos(ref: str) -> list[str]:
    """Apellidos que la referencia atribuye al trabajo (formato APA o IEEE)."""
    corte = re.search(r"\(\s*(?:19|20)\d{2}|[\"“«]", ref)
    if not corte:
        return []
    inicio = ref[:corte.start()]
    apa = re.findall(rf"({_APELLIDO}),\s*{_INICIALES}", inicio)
    return apa or re.findall(rf"{_INICIALES}\s*({_APELLIDO})", inicio)


def _revisar_detalles(ref: str, hallado: dict) -> list[str]:
    """Coautores, revista y volumen que no cuadran con el registro."""
    difs = []
    registrados = {p for a in hallado.get("autores", []) for p in palabras(a)}
    if registrados:
        ajenos = [a for a in autores_escritos(ref) if not set(palabras(a)) & registrados]
        if ajenos:
            difs.append("autores que no figuran en el registro: " + ", ".join(ajenos))
    volumen = re.search(r"\bvol\.?\s*(\d+)|\b(\d+)\s*\(\d+\)", ref, re.I)
    escrito = volumen and (volumen[1] or volumen[2])
    revistas = hallado.get("revistas", [])
    if revistas:
        claves = {p[:4] for r in revistas for p in palabras(r) if p not in _VACIAS and len(p) > 2}
        # el DOI y las direcciones suelen contener el nombre de la revista: no cuentan
        texto = re.sub(r"https?://\S+", " ", DOI.sub(" ", ref))
        if claves and not claves & {p[:4] for p in palabras(texto)}:
            difs.append(f"la publicación registrada es «{revistas[0]}»")
    if escrito and hallado.get("volumen") and escrito != hallado["volumen"]:
        difs.append(f"el volumen registrado es {hallado['volumen']}")
    if escrito and hallado.get("arxiv"):
        difs.append("arXiv no registra revista ni volumen: compruébalos aparte")
    return difs


def comparar(ref: str, hallado: dict) -> tuple[str, list[str]]:
    """Devuelve (estado, diferencias) entre la referencia escrita y el registro hallado."""
    en_ref, t = palabras(ref), palabras(hallado["titulo"])
    apellido, anio = hallado["apellido"], hallado["anio"]
    if not t:
        return "no_encontrada", []
    if len(t) < 4:  # títulos cortos: deben aparecer seguidos
        cobertura = 1.0 if f" {' '.join(t)} " in f" {' '.join(en_ref)} " else 0.0
    else:
        cobertura = sum(p in en_ref for p in t) / len(t)
    if cobertura < 0.6:
        return "no_encontrada", []

    difs = []
    if cobertura < 0.9:
        difs.append("el título no coincide del todo")
    if apellido and not set(palabras(apellido)) <= set(en_ref):
        difs.append(f"no aparece el autor «{apellido}»")
        if cobertura < 0.9:  # ni el título ni el autor: es otro trabajo
            return "no_encontrada", []
    anios = [int(a) for a in re.findall(r"\b(?:19|20)\d{2}\b", DOI.sub(" ", ARXIV.sub(" ", ref)))]
    if anio and anios and all(abs(a - anio) > 1 for a in anios):
        difs.append(f"el año registrado es {anio}")
    difs += _revisar_detalles(ref, hallado)
    return ("revisar" if difs else "encontrada"), difs


def _de_crossref(item: dict) -> dict:
    partes = (item.get("issued") or {}).get("date-parts") or [[None]]
    autores = item.get("author") or [{}]
    return {
        "titulo": (item.get("title") or [""])[0],
        "apellido": autores[0].get("family", ""),
        "autores": [a.get("family") or a.get("name", "") for a in item.get("author") or []],
        "revistas": (item.get("container-title") or []) + (item.get("short-container-title") or []),
        "volumen": str(item.get("volume") or ""),
        "anio": partes[0][0] if partes[0] else None,
        "url": f"https://doi.org/{item['DOI']}" if item.get("DOI") else "",
    }


def _resultado(ref: str, estado: str, detalle: str = "", hallado: dict | None = None) -> dict:
    hallado = hallado or {}
    return {
        "referencia": ref, "estado": estado, "detalle": detalle,
        "titulo": hallado.get("titulo", ""), "url": hallado.get("url", ""),
    }


async def _verificar(client: httpx.AsyncClient, ref: str) -> dict:
    doi, arxiv = DOI.search(ref), ARXIV.search(ref)
    try:
        if arxiv:
            r = await client.get("https://export.arxiv.org/api/query", params={"id_list": arxiv[1]})
            r.raise_for_status()
            e = ET.fromstring(r.text).find(f"{ATOM}entry")
            if e is None or e.find(f"{ATOM}published") is None:
                return _resultado(ref, "no_encontrada", "ese ID de arXiv no existe")
            autores = [a.text or "" for a in e.findall(f"{ATOM}author/{ATOM}name")]
            candidatos = [{
                "titulo": " ".join(e.findtext(f"{ATOM}title", "").split()),
                "apellido": autores[0].split()[-1] if autores else "",
                "autores": autores,
                "arxiv": True,
                "anio": None,  # las versiones publicadas suelen tener otro año
                "url": f"https://arxiv.org/abs/{arxiv[1]}",
            }]
        elif doi:
            r = await client.get("https://api.crossref.org/works/" + quote(doi[0].rstrip(".,;)]"), safe="/"))
            if r.status_code == 404:
                return _resultado(ref, "revisar", "el DOI no está en Crossref; ábrelo en doi.org")
            r.raise_for_status()
            candidatos = [_de_crossref(r.json()["message"])]
        else:
            r = await client.get("https://api.crossref.org/works",
                                 params={"query.bibliographic": ref[:400], "rows": 5})
            r.raise_for_status()
            candidatos = [_de_crossref(i) for i in r.json()["message"]["items"]]
    except (httpx.HTTPError, ValueError, KeyError, ET.ParseError):
        return _resultado(ref, "error", "no se pudo consultar; intenta de nuevo")

    orden = {"encontrada": 0, "revisar": 1, "no_encontrada": 2}
    evaluados = [(comparar(ref, c), c) for c in candidatos]
    if not evaluados:
        return _resultado(ref, "no_encontrada")
    (estado, difs), mejor = min(evaluados, key=lambda x: (orden[x[0][0]], len(x[0][1])))
    if estado == "no_encontrada":
        if doi or arxiv:  # el identificador existe pero es de otro trabajo
            return _resultado(ref, "revisar", "el identificador pertenece a otro trabajo", mejor)
        return _resultado(ref, "no_encontrada")
    return _resultado(ref, estado, "; ".join(difs), mejor)


@router.post("", dependencies=[Depends(limitar("verificar", 10))])
async def verify(data: VerifyRequest):
    refs = [r.strip()[:1000] for r in data.referencias if r.strip()]
    limite = asyncio.Semaphore(3)

    async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                 headers={"User-Agent": "InvestigarAI/1.0"}) as client:
        async def uno(ref):
            async with limite:
                return await _verificar(client, ref)

        return await asyncio.gather(*(uno(r) for r in refs))


@router.get("/buscar", dependencies=[Depends(limitar("crossref", 20))])
async def buscar(q: str = Query(min_length=1, max_length=300)):
    """Trabajos de Crossref sobre un tema, para cuando no hay búsqueda web."""
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                     headers={"User-Agent": "InvestigarAI/1.0"}) as client:
            r = await client.get("https://api.crossref.org/works",
                                 params={"query.bibliographic": q, "rows": 6})
            r.raise_for_status()
            items = r.json()["message"]["items"]
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(502, "Crossref no respondió") from None
    trabajos = []
    for item in items:
        t = _de_crossref(item)
        if t["titulo"] and t["url"]:
            resumen = " ".join(re.sub(r"<[^>]+>", " ", item.get("abstract") or "").split())
            trabajos.append({"titulo": t["titulo"], "autores": t["autores"], "anio": t["anio"], "uri": t["url"],
                             "donde": (t["revistas"] or [""])[0], "resumen": resumen[:500]})
    return trabajos
