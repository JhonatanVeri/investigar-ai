"""Búsqueda en arXiv desde el servidor: su API no permite consultarla desde el navegador."""
import re

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from backend.limite import limitar

router = APIRouter(prefix="/api/arxiv", tags=["arxiv"])


@router.get("", dependencies=[Depends(limitar("arxiv", 20))])
async def buscar(q: str = Query(min_length=1, max_length=300),
                 cat: str = Query("all", pattern=r"^[A-Za-z.\-]{1,20}$")):
    # sin el AND arXiv une las palabras con OR y devuelve cientos de miles de resultados
    terminos = " AND ".join(f"all:{t}" for t in re.findall(r'"[^"]+"|[^\s"()&]+', q))
    if not terminos:
        raise HTTPException(422, "Escribe qué buscar")
    consulta = terminos if cat == "all" else f"({terminos}) AND cat:{cat}"
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            r = await client.get("https://export.arxiv.org/api/query", params={
                "search_query": consulta, "start": 0, "max_results": 10,
                "sortBy": "relevance", "sortOrder": "descending"})
    except httpx.HTTPError:
        raise HTTPException(502, "arXiv no respondió") from None
    if r.status_code != 200:
        raise HTTPException(502, f"arXiv respondió con código {r.status_code}; espera un momento")
    return Response(r.content, media_type="application/xml")
