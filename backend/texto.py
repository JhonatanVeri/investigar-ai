"""Utilidades de texto compartidas."""
import re
import unicodedata


def palabras(texto: str) -> list[str]:
    """Palabras en minúsculas y sin tildes, para comparar."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plano)
