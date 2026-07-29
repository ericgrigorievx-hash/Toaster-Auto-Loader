from __future__ import annotations

from pathlib import Path
import json

from .detection import RESKIN_TYPES
from .models import Project


def build_manifest(project: Project) -> dict:
    entries: list[dict] = []
    for resource in project.resources:
        if not resource.include or resource.type not in RESKIN_TYPES:
            continue
        item = {
            "name": resource.name or Path(resource.relative_path).stem,
            "type": resource.type,
            "path": resource.relative_path.replace("\\", "/"),
        }
        if resource.prefab_name and resource.type == "arena":
            item["prefabName"] = resource.prefab_name
        entries.append(item)
    return {
        "name": project.name,
        "unique-id": project.unique_id,
        "pack-version": project.pack_version,
        "version": project.version,
        "reskins": entries,
    }


def write_manifest(project: Project, destination: str | Path) -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_manifest(project), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
