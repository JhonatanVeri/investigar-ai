"""Crea una cuenta o cambia su contraseña:  python scripts/crear_usuario.py"""
import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from fastapi import HTTPException  # noqa: E402

from backend.auth import MIN_CLAVE, cifrar, validar_clave, validar_usuario  # noqa: E402
from backend.db.database import AsyncSessionLocal, create_tables, engine  # noqa: E402
from backend.models import User  # noqa: E402


async def guardar(nombre: str, clave: str):
    await create_tables()
    async with AsyncSessionLocal() as db:
        usuario = await db.scalar(select(User).where(User.username == nombre))
        if usuario:
            usuario.password_hash = cifrar(clave)
            usuario.active = True  # sirve también para recuperar el acceso
        else:
            primera = not await db.scalar(select(User.id).limit(1))
            db.add(User(username=nombre, password_hash=cifrar(clave), is_admin=primera))
        await db.commit()
    await engine.dispose()
    print("Contraseña cambiada." if usuario else "Cuenta creada.")


if __name__ == "__main__":
    nombre = input("Usuario: ")
    clave = getpass.getpass(f"Contraseña (mínimo {MIN_CLAVE}): ")
    try:
        nombre = validar_usuario(nombre)
        validar_clave(clave)
    except HTTPException as e:
        sys.exit(e.detail)
    if clave != getpass.getpass("Repite la contraseña: "):
        sys.exit("Las contraseñas no coinciden.")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(guardar(nombre, clave))
