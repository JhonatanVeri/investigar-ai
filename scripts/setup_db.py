#!/usr/bin/env python3
"""
Crea la base de datos y todas las tablas.
Uso: python scripts/setup_db.py
"""
import asyncio
import sys
from pathlib import Path

# Fix encoding on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Asegura que el root del proyecto esté en el path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.engine import make_url

from backend.config import get_settings
from backend.db.database import Base, create_tables, engine
from backend import models  # noqa — registra los modelos


async def main():
    settings = get_settings()
    print(f"📦 Conectando a: {make_url(settings.database_url).render_as_string(hide_password=True)}")
    print("⚙️  Creando tablas...")
    try:
        await create_tables()
        print("✅ Tablas creadas exitosamente:")
        for tabla in Base.metadata.tables:
            print(f"   • {tabla}")
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
