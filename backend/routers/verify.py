"""Verifica que las referencias de una bibliografía existan (Crossref y arXiv)."""
import asyncio
import re
import unicodedata
import xml.etree.ElementTree as ET
from urllib.parse import quote

import httpx
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/verify", tags=["verify"])

DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
ARXIV = re.compile(r"arxiv(?:\.org/(?:abs|pdf)/|\s*:\s*)([a-z\-]+/\d{7}|\d{4}\.\d{4,5})", re.I)
ATOM = "{http://www.w3.org/2005/Atom}"


class VerifyRequest(BaseModel):
    referencias: list[str] = Field(max_length=30)


def _palabras(texto: str) -> list[str]:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plano)


def comparar(ref: str, titulo: str, apellido: str, anio: int | None) -> tuple[str, list[str]]:
    """Devuelve (estado, diferencias) entre la referencia escrita y el registro hallado."""
    en_ref, t = _palabras(ref), _palabras(titulo)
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
    if apellido and not set(_palabras(apellido)) <= set(en_ref):
        difs.append(f"no aparece el autor «{apellido}»")
        if cobertura < 0.9:  # ni el título ni el autor: es otro trabajo
            return "no_encontrada", []
    anios = [int(a) for a in re.findall(r"\b(?:19|20)\d{2}\b", DOI.sub(" ", ARXIV.sub(" ", ref)))]
    if anio and anios and all(abs(a - anio) > 1 for a in anios):
        difs.append(f"el año registrado es {anio}")
    return ("revisar" if difs else "encontrada"), difs


def _de_crossref(item: dict) -> dict:
    partes = (item.get("issued") or {}).get("date-parts") or [[None]]
    autores = item.get("author") or [{}]
    return {
        "titulo": (item.get("title") or [""])[0],
        "apellido": autores[0].get("family", ""),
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
            autor = e.findtext(f"{ATOM}author/{ATOM}name", "")
            candidatos = [{
                "titulo": " ".join(e.findtext(f"{ATOM}title", "").split()),
                "apellido": autor.split()[-1] if autor else "",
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
    evaluados = [(comparar(ref, c["titulo"], c["apellido"], c["anio"]), c) for c in candidatos]
    if not evaluados:
        return _resultado(ref, "no_encontrada")
    (estado, difs), mejor = min(evaluados, key=lambda x: (orden[x[0][0]], len(x[0][1])))
    if estado == "no_encontrada":
        if doi or arxiv:  # el identificador existe pero es de otro trabajo
            return _resultado(ref, "revisar", "el identificador pertenece a otro trabajo", mejor)
        return _resultado(ref, "no_encontrada")
    return _resultado(ref, estado, "; ".join(difs), mejor)


@router.post("")
async def verify(data: VerifyRequest):
    refs = [r.strip()[:1000] for r in data.referencias if r.strip()]
    limite = asyncio.Semaphore(3)

    async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                 headers={"User-Agent": "InvestigarAI/1.0"}) as client:
        async def uno(ref):
            async with limite:
                return await _verificar(client, ref)

        return await asyncio.gather(*(uno(r) for r in refs))
