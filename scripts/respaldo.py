"""Copia de seguridad de la base en un JSON:  python scripts/respaldo.py

Carpeta: variable BACKUP_DIR (por defecto ../respaldos, fuera del repositorio).
Se conserva la última copia de cada uno de los últimos BACKUP_KEEP días (14) y de 8 semanas. Incluye conversaciones y hashes
de contraseñas: guárdala como información privada.
"""
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from sqlalchemy import inspect, select  # noqa: E402

from backend.db.database import Base, engine  # noqa: E402
from backend import models  # noqa: E402,F401


async def volcar() -> dict:
    datos = {}
    async with engine.connect() as c:
        # todas las tablas salen de la misma instantánea: no quedan mensajes sin su conversación
        await c.execution_options(isolation_level="REPEATABLE READ")
        # una base sin actualizar puede no tener todas las tablas ni columnas
        existentes = await c.run_sync(lambda s: {
            t: {col["name"] for col in inspect(s).get_columns(t)} for t in inspect(s).get_table_names()})
        for tabla in Base.metadata.sorted_tables:
            if tabla.name in existentes:
                columnas = [col for col in tabla.columns if col.name in existentes[tabla.name]]
                datos[tabla.name] = [dict(f) for f in (await c.execute(select(*columnas))).mappings()]
    return datos


def guardar(datos: dict, carpeta: Path, conservar: int) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"investigar_{datetime.now():%Y%m%d_%H%M%S}.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, default=lambda v: v.isoformat()), encoding="utf-8")
    depurar(carpeta, conservar)
    return destino


def depurar(carpeta: Path, dias: int, semanas: int = 8):
    """Se queda la última copia de cada uno de los últimos días y semanas con copias."""
    copias = sorted(carpeta.glob("investigar_*.json"), reverse=True)  # el nombre lleva la fecha
    por_dia, por_semana = {}, {}
    for copia in copias:
        try:
            fecha = datetime.strptime(copia.stem.split("_")[1], "%Y%m%d")
        except (IndexError, ValueError):
            continue
        por_dia.setdefault(fecha.date(), copia)
        por_semana.setdefault(fecha.isocalendar()[:2], copia)
    quedan = {*list(por_dia.values())[:dias], *list(por_semana.values())[:semanas]}
    for copia in copias:
        if copia not in quedan:
            copia.unlink()


async def main():
    datos = await volcar()
    await engine.dispose()
    carpeta = Path(os.environ.get("BACKUP_DIR") or RAIZ.parent / "respaldos")
    destino = guardar(datos, carpeta, max(1, int(os.environ.get("BACKUP_KEEP", "14"))))
    print(f"Copia guardada en {destino}:", {t: len(f) for t, f in datos.items()})


if __name__ == "__main__":
    asyncio.run(main())
