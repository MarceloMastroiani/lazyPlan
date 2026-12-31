"""Captura rápida desde texto: título #tags !prioridad @stack.

La sintaxis es deliberadamente simple y determinista, sin IA:
- ``#etiqueta`` agrega una etiqueta (en minúsculas).
- ``!alta``, ``!media`` o ``!baja`` fija la prioridad.
- ``@Tecnología`` agrega un ítem al stack.
Todo lo demás forma el título.
"""

from dataclasses import dataclass, field

from lazyplan.models import Priority


@dataclass
class QuickCapture:
    title: str = ""
    tags: list[str] = field(default_factory=list)
    stack: list[str] = field(default_factory=list)
    priority: Priority | None = None


def _clean_tag(token: str) -> str:
    value = token.strip().lower().rstrip(",.;:")
    return value.lstrip("#")


def _clean_stack(token: str) -> str:
    return token.strip().rstrip(",.;:").lstrip("@")


def parse_quick_capture(text: str) -> QuickCapture:
    """Separa texto libre en título, tags, prioridad y stack."""
    result = QuickCapture()
    title_tokens: list[str] = []

    for token in text.split():
        if token.startswith("#") and len(token) > 1:
            tag = _clean_tag(token)
            if tag and tag not in result.tags:
                result.tags.append(tag)
            continue

        if token.startswith("@") and len(token) > 1:
            item = _clean_stack(token)
            if item and item not in result.stack:
                result.stack.append(item)
            continue

        if token.startswith("!") and len(token) > 1:
            candidate = token[1:].strip().lower().rstrip(",.;:")
            try:
                result.priority = Priority(candidate)
                continue
            except ValueError:
                pass

        title_tokens.append(token)

    result.title = " ".join(title_tokens).strip()
    return result
