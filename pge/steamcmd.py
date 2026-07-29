from __future__ import annotations

from pathlib import Path
from subprocess import PIPE, STDOUT, Popen
from typing import Callable
import os
import tempfile
import shutil
import urllib.request
import zipfile

from . import APP_ID
from .models import Project, PublicationRecord, utc_now
from .vdf import extract_published_file_id, serialize_workshop_vdf

VISIBILITY = {"public": 0, "friends": 1, "private": 2, "unlisted": 3}
STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"


class SteamCmdError(RuntimeError):
    pass


def install_steamcmd(destination: str | Path, progress: Callable[[str], None] | None = None) -> Path:
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    zip_path = destination / "steamcmd.zip"
    if progress:
        progress("Загрузка SteamCMD…")
    urllib.request.urlretrieve(STEAMCMD_URL, zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(destination)
    zip_path.unlink(missing_ok=True)
    executable = destination / ("steamcmd.exe" if os.name == "nt" else "steamcmd.sh")
    if not executable.exists():
        raise SteamCmdError("SteamCMD загружен, но исполняемый файл не найден.")
    return executable


class SteamCmdPublisher:
    def __init__(self, executable: str) -> None:
        self.executable = Path(executable)
        self.process: Popen[str] | None = None

    def publish(self, project: Project, content_folder: str, username: str, password: str,
                on_line: Callable[[str], None], on_guard_required: Callable[[], str | None]) -> str:
        if not self.executable.exists():
            raise SteamCmdError("SteamCMD не найден. Укажите путь в настройках или установите его из приложения.")
        preview = Path(project.preview_image)
        if not preview.exists():
            raise SteamCmdError("Изображение предпросмотра не найдено.")
        description = project.description.strip() or f"{project.name} — reskin pack for Puck and Toaster's Reskin Loader."
        temp_dir = Path(tempfile.mkdtemp(prefix="pge-workshop-"))
        vdf_path = temp_dir / "workshop_item.vdf"
        vdf_path.write_text(serialize_workshop_vdf(
            appid=APP_ID,
            published_file_id=project.published_file_id or "0",
            content_folder=content_folder,
            preview_file=str(preview),
            visibility=VISIBILITY.get(project.visibility, 2),
            title=project.name,
            description=description,
            change_note=project.change_note or "Updated from Puck General Events",
            tags=project.tags,
        ), encoding="utf-8")

        args = [str(self.executable), "+login", username]
        if password:
            args.append(password)
        args += ["+workshop_build_item", str(vdf_path), "+quit"]
        creationflags = 0x08000000 if os.name == "nt" else 0
        self.process = Popen(args, stdout=PIPE, stderr=STDOUT, stdin=PIPE, text=True,
                            encoding="utf-8", errors="replace", creationflags=creationflags)
        output: list[str] = []
        guard_sent = False
        assert self.process.stdout is not None
        for raw in self.process.stdout:
            line = raw.rstrip()
            output.append(line)
            safe_line = line.replace(password, "***") if password else line
            on_line(safe_line)
            lower = line.lower()
            if not guard_sent and ("steam guard" in lower or "two-factor" in lower or "two factor" in lower):
                code = on_guard_required()
                if code and self.process.stdin:
                    self.process.stdin.write(code.strip() + "\n")
                    self.process.stdin.flush()
                    guard_sent = True
        code = self.process.wait()
        updated = vdf_path.read_text(encoding="utf-8", errors="ignore")
        published_id = extract_published_file_id(updated)
        joined = "\n".join(output)
        shutil.rmtree(temp_dir, ignore_errors=True)
        if code != 0 or not published_id or published_id == "0":
            message = self._friendly_error(joined, code)
            raise SteamCmdError(message)
        project.published_file_id = published_id
        project.publication_history.append(PublicationRecord(
            at=utc_now(), version=project.version, published_file_id=published_id,
            change_note=project.change_note,
        ))
        return published_id

    @staticmethod
    def _friendly_error(output: str, code: int) -> str:
        lower = output.lower()
        if "invalid password" in lower or "password check failed" in lower:
            return "Steam отклонил пароль. Проверьте данные входа."
        if "steam guard" in lower:
            return "Не удалось подтвердить Steam Guard. Повторите публикацию и введите новый код."
        if "access denied" in lower or "insufficient privilege" in lower:
            return "У аккаунта нет прав на публикацию этого Workshop-предмета."
        if "legal agreement" in lower:
            return "Нужно принять соглашение Steam Workshop и повторить публикацию."
        if "no connection" in lower or "failed to connect" in lower:
            return "SteamCMD не смог подключиться к Steam. Проверьте интернет."
        return f"SteamCMD завершился с ошибкой ({code}). Откройте технический журнал для деталей."
