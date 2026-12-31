"""Conversión de títulos a slugs compartida por carpetas y GitHub."""

import re


def to_slug(title: str) -> str:
    """Convierte un título a un nombre seguro para carpetas y repositorios."""
    slug = (title or "").lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "mi-proyecto"
