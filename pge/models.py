from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Resource:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    source_path: str = ""
    relative_path: str = ""
    type: str = "additional"
    category: str = "Other"
    confidence: float = 0.0
    status: str = "ready"
    size: int = 0
    prefab_name: str = "Arena"
    include: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Resource":
        allowed = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in allowed})


@dataclass
class PublicationRecord:
    at: str
    version: str
    published_file_id: str
    change_note: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PublicationRecord":
        return cls(**data)


@dataclass
class Project:
    format_version: int = 1
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Untitled Pack"
    author: str = "PGE Community"
    description: str = ""
    version: str = "1.0.0"
    pack_version: str = "1"
    unique_id: str = field(default_factory=lambda: f"pge-{uuid.uuid4().hex[:12]}")
    created_at: str = field(default_factory=utc_now)
    modified_at: str = field(default_factory=utc_now)
    root_path: str = ""
    preview_image: str = ""
    visibility: str = "private"
    tags: list[str] = field(default_factory=lambda: ["puck", "reskin"])
    change_note: str = "Initial release"
    published_file_id: str = "0"
    resources: list[Resource] = field(default_factory=list)
    publication_history: list[PublicationRecord] = field(default_factory=list)

    @property
    def project_file(self) -> Path:
        return Path(self.root_path) / "project.json"

    def touch(self) -> None:
        self.modified_at = utc_now()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        raw_resources = data.pop("resources", [])
        raw_history = data.pop("publication_history", [])
        allowed = cls.__dataclass_fields__.keys()
        project = cls(**{k: v for k, v in data.items() if k in allowed})
        project.resources = [Resource.from_dict(item) for item in raw_resources]
        project.publication_history = [PublicationRecord.from_dict(item) for item in raw_history]
        return project
