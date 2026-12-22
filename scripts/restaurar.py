"""Restaura una copia en una base VACÍA:  python scripts/restaurar.py archivo.json"""
import asyncio
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import Date, DateTime, func, select, text  # noqa: E402

from backend.db.database import Base, create_tables, engine  # noqa: E402


def _convertir(columna, valor):
    if valor is None:
        return None
    if isinstance(columna.type, DateTime):
        return datetime.fromisoformat(valor)
    return date.fromisoformat(valor) if isinstance(columna.type, Date) else valor


async def restaurar(datos: dict):
    async with engine.begin() as c:  # todo o nada
        for tabla in Base.metadata.sorted_tables:
            if await c.scalar(select(func.count()).select_from(tabla)):
                raise SystemExit(f"La tabla {tabla.name} tiene datos. Restaura solo en una base vacía.")
        for tabla in Base.metadata.sorted_tables:
            filas = [{k: _convertir(tabla.c[k], v) for k, v in f.items() if k in tabla.c}
                     for f in datos.get(tabla.name, [])]
            if filas:
                await c.execute(tabla.insert(), filas)
            if "id" in tabla.c:  # que los próximos ids no choquen
                await c.execute(text(f"SELECT setval(pg_get_serial_sequence('{tabla.name}', 'id'), "
                                     f"COALESCE((SELECT max(id) FROM {tabla.name}), 0) + 1, false)"))


async def main():
    datos = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    await create_tables()
    await restaurar(datos)
    await engine.dispose()
    print("Restaurado:", {t: len(f) for t, f in datos.items()})


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    asyncio.run(main())
