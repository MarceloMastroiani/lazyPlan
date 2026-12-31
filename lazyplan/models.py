from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid


class Status(str, Enum):
    CRUDA      = "cruda"
    ACTIVA     = "activa"
    PAUSADA    = "pausada"
    DESCARTADA = "descartada"


class Priority(str, Enum):
    NINGUNA = "ninguna"
    BAJA    = "baja"
    MEDIA   = "media"
    ALTA    = "alta"


STATUS_LABELS = {
    Status.CRUDA:      "🟡 Cruda",
    Status.ACTIVA:     "🟢 Activa",
    Status.PAUSADA:    "⚪ Pausada",
    Status.DESCARTADA: "🔴 Descartada",
}

PRIORITY_LABELS = {
    Priority.NINGUNA: "—",
    Priority.BAJA:    "⚪ Baja",
    Priority.MEDIA:   "🟡 Media",
    Priority.ALTA:    "🔴 Alta",
}

PRIORITY_RANK = {
    Priority.ALTA:    0,
    Priority.MEDIA:   1,
    Priority.BAJA:    2,
    Priority.NINGUNA: 3,
}


@dataclass
class Project:
    title:       str
    id:          str       = field(default_factory=lambda: str(uuid.uuid4())[:8])
    description: str       = ""
    stack:       list[str] = field(default_factory=list)
    status:      Status    = Status.CRUDA
    links:       list[str] = field(default_factory=list)
    github_url:  str       = ""
    folder_path: str       = ""
    tags:        list[str] = field(default_factory=list)
    priority:    Priority  = Priority.NINGUNA
    next_action: str       = ""
    created_at:  str       = field(default_factory=lambda: datetime.now().isoformat())
    updated_at:  str       = field(default_factory=lambda: datetime.now().isoformat())

    def touch(self):
        self.updated_at = datetime.now().isoformat()

    @property
    def stack_str(self) -> str:
        return ", ".join(self.stack) if self.stack else "—"

    @property
    def tags_str(self) -> str:
        return ", ".join(self.tags) if self.tags else "—"

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def priority_label(self) -> str:
        return PRIORITY_LABELS.get(self.priority, self.priority)

    def to_dict(self) -> dict:
        """Representación JSON-friendly para la CLI y exportaciones."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "stack": list(self.stack),
            "status": self.status.value,
            "links": list(self.links),
            "github_url": self.github_url,
            "folder_path": self.folder_path,
            "tags": list(self.tags),
            "priority": self.priority.value,
            "next_action": self.next_action,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
