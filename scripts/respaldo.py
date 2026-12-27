"""Copia de seguridad de la base en un JSON:  python scripts/respaldo.py

Carpeta: variable BACKUP_DIR (por defecto ../respaldos, fuera del repositorio).
Se conservan las últimas BACKUP_KEEP copias (14). Incluye conversaciones y hashes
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
    for viejo in sorted(carpeta.glob("investigar_*.json"))[:-conservar]:
        viejo.unlink()
    return destino


async def main():
    datos = await volcar()
    await engine.dispose()
    carpeta = Path(os.environ.get("BACKUP_DIR") or RAIZ.parent / "respaldos")
    destino = guardar(datos, carpeta, max(1, int(os.environ.get("BACKUP_KEEP", "14"))))
    print(f"Copia guardada en {destino}:", {t: len(f) for t, f in datos.items()})


if __name__ == "__main__":
    asyncio.run(main())
