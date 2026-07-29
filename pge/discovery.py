from __future__ import annotations

from pathlib import Path
import os
import re

from .settings_store import Settings


def _steam_from_registry() -> Path | None:
    if os.name != "nt":
        return None
    try:
        import winreg
        for key_path in (r"Software\Valve\Steam", r"Software\WOW6432Node\Valve\Steam"):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    value, _ = winreg.QueryValueEx(key, "SteamPath")
                    path = Path(value)
                    if path.exists():
                        return path
            except OSError:
                continue
    except Exception:
        return None
    return None


def _library_paths(steam: Path) -> list[Path]:
    paths = [steam]
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    if not vdf.exists():
        return paths
    text = vdf.read_text(encoding="utf-8", errors="ignore")
    for raw in re.findall(r'"path"\s+"([^"]+)"', text):
        candidate = Path(raw.replace("\\\\", "\\"))
        if candidate.exists() and candidate not in paths:
            paths.append(candidate)
    return paths


def discover(existing: Settings) -> Settings:
    steam = Path(existing.steam_path) if existing.steam_path else None
    if not steam or not steam.exists():
        steam = _steam_from_registry()
    if not steam:
        defaults = [Path(r"C:\Program Files (x86)\Steam"), Path(r"C:\Program Files\Steam")]
        steam = next((p for p in defaults if p.exists()), None)
    if steam:
        existing.steam_path = str(steam)
        for library in _library_paths(steam):
            manifest = library / "steamapps" / "appmanifest_2994020.acf"
            game = library / "steamapps" / "common" / "Puck"
            if manifest.exists() or game.exists():
                existing.game_path = str(game)
                existing.local_reskin_path = str(game / "reskinpacks")
                existing.workshop_path = str(library / "steamapps" / "workshop" / "content" / "2994020")
                break
    if not existing.projects_path:
        existing.projects_path = str(Path.home() / "Documents" / "Puck General Events" / "Projects")
    default_steamcmd = Path(existing.steamcmd_path) if existing.steamcmd_path else None
    if not default_steamcmd or not default_steamcmd.exists():
        candidate = Path(existing.projects_path).parent / "Tools" / "steamcmd" / ("steamcmd.exe" if os.name == "nt" else "steamcmd.sh")
        existing.steamcmd_path = str(candidate)
    return existing
