from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re

from .detection import RESKIN_TYPES
from .models import Project


@dataclass(frozen=True)
class Issue:
    level: str
    code: str
    message: str
    resource_id: str = ""


def validate_project(project: Project, for_workshop: bool = False) -> list[Issue]:
    issues: list[Issue] = []
    if not project.name.strip():
        issues.append(Issue("error", "name_missing", "Укажите название пака."))
    if not re.fullmatch(r"[0-9A-Za-z._-]+", project.unique_id or ""):
        issues.append(Issue("error", "unique_id_invalid", "Unique ID может содержать только латиницу, цифры, точку, дефис и подчёркивание."))
    if not project.resources:
        issues.append(Issue("error", "resources_empty", "Добавьте хотя бы один файл."))

    seen_paths: set[str] = set()
    for resource in project.resources:
        if not resource.include:
            continue
        source = Path(resource.source_path)
        if not source.is_file():
            issues.append(Issue("error", "file_missing", f"Файл не найден: {source.name}", resource.id))
        rel = resource.relative_path.replace("\\", "/")
        pure = PurePosixPath(rel)
        if pure.is_absolute() or ".." in pure.parts:
            issues.append(Issue("error", "unsafe_path", f"Небезопасный путь: {rel}", resource.id))
        key = rel.lower()
        if key in seen_paths:
            issues.append(Issue("error", "duplicate_path", f"Повторяющийся путь: {rel}", resource.id))
        seen_paths.add(key)
        if resource.type == "additional" and source.suffix.lower() in {".exe", ".dll", ".bat", ".cmd", ".ps1", ".scr"}:
            issues.append(Issue("warning", "executable_file", f"Исполняемый файл будет опубликован как дополнительный: {source.name}", resource.id))
        if resource.type not in RESKIN_TYPES and resource.type not in {"additional", "preset", "arena_bundle", "arena_manifest"}:
            issues.append(Issue("warning", "unknown_type", f"Неизвестный тип ресурса: {resource.type}", resource.id))
        if resource.type == "arena_bundle":
            issues.append(Issue("warning", "arena_dependency", "Для полной арены пользователям требуется мод SceneryChanger.", resource.id))

    if for_workshop:
        if not project.preview_image or not Path(project.preview_image).is_file():
            issues.append(Issue("error", "preview_missing", "Добавьте изображение предпросмотра Workshop."))
        if not project.description.strip():
            issues.append(Issue("warning", "description_missing", "Описание пустое — будет использовано автоматически созданное."))
    return issues
