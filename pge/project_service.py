from __future__ import annotations

from pathlib import Path
from shutil import copy2, copytree, rmtree
import hashlib
import json
import os
import re
import tempfile
import zipfile
import uuid

from .detection import detect_resource
from .manifest import write_manifest
from .models import Project, Resource


def safe_name(value: str, fallback: str = "pack") -> str:
    value = re.sub(r"[^0-9A-Za-zА-Яа-я._ -]+", "", value).strip().replace(" ", "-")
    value = re.sub(r"-+", "-", value)
    return value[:80] or fallback


def unique_destination(folder: Path, filename: str) -> Path:
    candidate = folder / filename
    stem, suffix = candidate.stem, candidate.suffix
    index = 2
    while candidate.exists():
        candidate = folder / f"{stem}-{index}{suffix}"
        index += 1
    return candidate


class ProjectService:
    def __init__(self, projects_root: str) -> None:
        self.projects_root = Path(projects_root)
        self.projects_root.mkdir(parents=True, exist_ok=True)

    def new_project(self, name: str = "Untitled Pack", author: str = "PGE Community") -> Project:
        project = Project(name=name, author=author)
        folder = unique_destination(self.projects_root, safe_name(name))
        folder.mkdir(parents=True)
        (folder / "sources").mkdir()
        (folder / "build").mkdir()
        (folder / "exports").mkdir()
        project.root_path = str(folder)
        self.save(project)
        return project

    def save(self, project: Project) -> None:
        project.touch()
        path = Path(project.root_path)
        path.mkdir(parents=True, exist_ok=True)
        project.project_file.write_text(json.dumps(project.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    def load(self, project_file_or_folder: str | Path) -> Project:
        path = Path(project_file_or_folder)
        if path.is_dir():
            path = path / "project.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        project = Project.from_dict(data)
        if not project.root_path:
            project.root_path = str(path.parent)
        return project

    def list_projects(self) -> list[Project]:
        projects: list[Project] = []
        if not self.projects_root.exists():
            return projects
        for project_file in self.projects_root.glob("*/project.json"):
            try:
                projects.append(self.load(project_file))
            except Exception:
                continue
        return sorted(projects, key=lambda item: item.modified_at, reverse=True)

    def _safe_extract_zip(self, archive_path: Path, destination: Path) -> list[Path]:
        destination.mkdir(parents=True, exist_ok=True)
        extracted: list[Path] = []
        with zipfile.ZipFile(archive_path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                # Skip Unix symlink entries and unsafe paths.
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    continue
                relative = Path(info.filename.replace("\\", "/"))
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError(f"Unsafe ZIP path: {info.filename}")
                target = (destination / relative).resolve()
                if destination.resolve() not in target.parents:
                    raise ValueError(f"Unsafe ZIP path: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open("wb") as output:
                    output.write(source.read())
                extracted.append(target)
        return extracted

    def import_paths(self, project: Project, paths: list[str]) -> list[Resource]:
        files: list[Path] = []
        manifest_roots: list[tuple[Path, dict]] = []
        import_temp = Path(project.root_path) / ".imports"
        import_temp.mkdir(parents=True, exist_ok=True)
        for raw in paths:
            path = Path(raw)
            if path.is_file() and path.suffix.lower() == ".zip":
                extract_root = import_temp / uuid.uuid4().hex
                self._safe_extract_zip(path, extract_root)
                path = extract_root
            if path.is_dir():
                manifest_path = path / "reskinpack.json"
                if manifest_path.exists():
                    try:
                        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                        manifest_roots.append((path.resolve(), manifest))
                        project.name = manifest.get("name") or project.name
                        project.unique_id = manifest.get("unique-id") or project.unique_id
                        project.pack_version = str(manifest.get("pack-version") or project.pack_version)
                        project.version = str(manifest.get("version") or project.version)
                    except Exception:
                        pass
                files.extend(p for p in path.rglob("*") if p.is_file() and p.name.lower() != "reskinpack.json")
            elif path.is_file():
                files.append(path)

        explicit: dict[Path, dict] = {}
        for root, manifest in manifest_roots:
            for entry in manifest.get("reskins", []):
                raw_path = str(entry.get("path", "")).replace("\\", "/")
                if not raw_path:
                    continue
                candidate = (root / raw_path).resolve()
                if root == candidate or root in candidate.parents:
                    explicit[candidate] = entry

        added: list[Resource] = []
        source_root = Path(project.root_path) / "sources"
        source_root.mkdir(parents=True, exist_ok=True)
        for source in files:
            detection = detect_resource(source)
            entry = explicit.get(source.resolve())
            resource_type = str(entry.get("type")) if entry else detection.type
            resource_name = str(entry.get("name")) if entry and entry.get("name") else source.stem.replace("_", " ").strip().title()
            relative_path = str(entry.get("path")).replace("\\", "/") if entry else ""
            if not relative_path:
                relative_path = f"{detection.relative_folder}/{safe_name(source.stem) + source.suffix.lower()}".replace("\\", "/")
            destination = unique_destination(source_root, safe_name(source.stem) + source.suffix.lower())
            copy2(source, destination)
            category = detection.category
            if resource_type in {"jersey_torso", "jersey_groin"}: category = "Jersey"
            elif resource_type == "helmet": category = "Helmet"
            elif resource_type in {"stick_attacker", "tape_attacker_blade", "tape_attacker_shaft"}: category = "Stick"
            elif resource_type in {"goalie_mask", "legpad", "stick_goalie", "tape_goalie_blade", "tape_goalie_shaft"}: category = "Goalie Equipment"
            elif resource_type == "puck": category = "Puck"
            elif resource_type == "rink_ice": category = "Ice"
            elif resource_type in {"net", "arena_bundle", "arena_manifest"}: category = "Arena"
            elif resource_type == "preset": category = "Preset"
            resource = Resource(
                name=resource_name,
                source_path=str(destination),
                relative_path=relative_path,
                type=resource_type,
                category=category,
                confidence=1.0 if entry else detection.confidence,
                status="ready" if entry or detection.confidence >= 0.6 else "review",
                size=destination.stat().st_size,
                prefab_name=str(entry.get("prefabName", "Arena")) if entry else "Arena",
            )
            project.resources.append(resource)
            added.append(resource)
        self.save(project)
        return added

    def remove_resource(self, project: Project, resource_id: str) -> None:
        resource = next((r for r in project.resources if r.id == resource_id), None)
        if resource:
            try:
                Path(resource.source_path).unlink(missing_ok=True)
            except OSError:
                pass
            project.resources = [r for r in project.resources if r.id != resource_id]
            self.save(project)

    def build(self, project: Project) -> Path:
        build_root = Path(project.root_path) / "build"
        final = build_root / "content"
        tmp = Path(tempfile.mkdtemp(prefix="pge-build-", dir=build_root))
        try:
            for resource in project.resources:
                if not resource.include:
                    continue
                source = Path(resource.source_path)
                destination = tmp / resource.relative_path
                destination.parent.mkdir(parents=True, exist_ok=True)
                copy2(source, destination)
            write_manifest(project, tmp / "reskinpack.json")
            if final.exists():
                backup = build_root / "content.backup"
                if backup.exists():
                    rmtree(backup)
                final.replace(backup)
                tmp.replace(final)
                rmtree(backup, ignore_errors=True)
            else:
                tmp.replace(final)
            self.save(project)
            return final
        except Exception:
            rmtree(tmp, ignore_errors=True)
            raise

    def install_local(self, project: Project, local_reskin_path: str) -> Path:
        built = self.build(project)
        root = Path(local_reskin_path)
        root.mkdir(parents=True, exist_ok=True)
        destination = root / safe_name(project.name)
        staging = root / f".{safe_name(project.name)}.staging"
        backup = root / f".{safe_name(project.name)}.backup"
        rmtree(staging, ignore_errors=True)
        copytree(built, staging)
        if destination.exists():
            rmtree(backup, ignore_errors=True)
            destination.replace(backup)
        staging.replace(destination)
        rmtree(backup, ignore_errors=True)
        return destination

    def export_zip(self, project: Project, destination: str | Path | None = None) -> Path:
        built = self.build(project)
        if destination is None:
            destination = Path(project.root_path) / "exports" / f"{safe_name(project.name)}-{project.version}.zip"
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file in built.rglob("*"):
                if file.is_file():
                    archive.write(file, file.relative_to(built))
        return destination
