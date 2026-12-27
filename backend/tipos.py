"""Tipos compartidos por las rutas."""
from typing import Annotated

from fastapi import Path

# un id fuera del rango de PostgreSQL daba un error 500
Id = Annotated[int, Path(ge=1, le=2_147_483_647)]
