from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import json
import os


def app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
        return base / "PuckGeneralEvents"
    return Path.home() / ".puck_general_events"


@dataclass
class Settings:
    steam_path: str = ""
    game_path: str = ""
    local_reskin_path: str = ""
    workshop_path: str = ""
    projects_path: str = ""
    steamcmd_path: str = ""
    steam_username: str = ""
    default_author: str = "PGE Community"
    auto_increment_version: bool = True
    open_after_publish: bool = True


class SettingsStore:
    def __init__(self) -> None:
        self.path = app_data_dir() / "settings.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> Settings:
        if not self.path.exists():
            settings = Settings()
            settings.projects_path = str(Path.home() / "Documents" / "Puck General Events" / "Projects")
            return settings
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            allowed = Settings.__dataclass_fields__.keys()
            return Settings(**{k: v for k, v in data.items() if k in allowed})
        except Exception:
            return Settings(projects_path=str(Path.home() / "Documents" / "Puck General Events" / "Projects"))

    def save(self, settings: Settings) -> None:
        self.path.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False), encoding="utf-8")
