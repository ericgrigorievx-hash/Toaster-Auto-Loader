from __future__ import annotations

from pathlib import Path
import re


def escape_vdf(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n")


def serialize_workshop_vdf(*, appid: int, published_file_id: str, content_folder: str,
                           preview_file: str, visibility: int, title: str,
                           description: str, change_note: str, tags: list[str]) -> str:
    fields = {
        "appid": str(appid),
        "publishedfileid": published_file_id or "0",
        "contentfolder": str(Path(content_folder).resolve()),
        "previewfile": str(Path(preview_file).resolve()),
        "visibility": str(visibility),
        "title": title,
        "description": description,
        "changenote": change_note,
        "tags": ",".join(tags),
    }
    lines = ['"workshopitem"', "{"]
    for key, value in fields.items():
        lines.append(f'    "{escape_vdf(key)}"    "{escape_vdf(value)}"')
    lines.append("}")
    return "\n".join(lines) + "\n"


def extract_published_file_id(vdf_text: str) -> str:
    match = re.search(r'"publishedfileid"\s+"(\d+)"', vdf_text, flags=re.IGNORECASE)
    return match.group(1) if match else "0"
