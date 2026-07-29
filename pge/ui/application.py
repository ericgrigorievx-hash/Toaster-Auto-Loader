from __future__ import annotations

import os
import queue
import subprocess
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from pge import APP_NAME, __version__
from pge.detection import RESKIN_TYPES
from pge.discovery import discover
from pge.models import Project, Resource
from pge.project_service import ProjectService
from pge.settings_store import Settings, SettingsStore
from pge.steamcmd import SteamCmdError, SteamCmdPublisher, install_steamcmd
from pge.validation import Issue, validate_project

BG = "#090909"
PANEL = "#151515"
PANEL_2 = "#1c1c1c"
BORDER = "#353535"
TEXT = "#f5f5f5"
MUTED = "#a7a7a7"
DIM = "#6f6f6f"
WHITE = "#f2f2f2"
BLACK = "#101010"
SUCCESS = "#5ca86a"
WARNING = "#d29b45"
ERROR = "#bd6b6b"
FONT = "Segoe UI"

TYPE_LABELS = {
    "jersey_torso": "Jersey",
    "jersey_groin": "Shorts",
    "helmet": "Helmet",
    "goalie_mask": "Goalie Mask",
    "legpad": "Goalie Pads",
    "stick_attacker": "Skater Stick",
    "stick_goalie": "Goalie Stick",
    "tape_attacker_blade": "Skater Blade Tape",
    "tape_attacker_shaft": "Skater Shaft Tape",
    "tape_goalie_blade": "Goalie Blade Tape",
    "tape_goalie_shaft": "Goalie Shaft Tape",
    "puck": "Puck",
    "rink_ice": "Ice",
    "net": "Goal Net",
    "arena_bundle": "Arena Bundle",
    "arena_manifest": "Arena Manifest",
    "preset": "Preset",
    "additional": "Other",
}
TYPE_OPTIONS = list(TYPE_LABELS)


def human_size(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"


class FlatButton(tk.Button):
    def __init__(self, parent, text: str, command=None, primary: bool = False, **kwargs):
        options = {
            "bg": WHITE if primary else PANEL,
            "fg": BLACK if primary else TEXT,
            "activebackground": "#d9d9d9" if primary else PANEL_2,
            "activeforeground": BLACK if primary else TEXT,
            "disabledforeground": DIM,
            "relief": "flat",
            "bd": 0,
            "cursor": "hand2",
            "font": (FONT, 11, "bold" if primary else "normal"),
            "padx": 18,
            "pady": 11,
            "highlightthickness": 1,
            "highlightbackground": BORDER,
        }
        options.update(kwargs)
        super().__init__(parent, text=text, command=command, **options)


class Card(tk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER, bd=0, **kwargs)


class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=PANEL):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind_all("<MouseWheel>", self._wheel)

    def _wheel(self, event):
        try:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except tk.TclError:
            pass


class BasePage(tk.Frame):
    def __init__(self, app: "PGEApp"):
        super().__init__(app.content, bg=BG)
        self.app = app

    def title(self, text: str, subtitle: str = ""):
        tk.Label(self, text=text, bg=BG, fg=TEXT, font=(FONT, 22, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(self, text=subtitle, bg=BG, fg=MUTED, font=(FONT, 11)).pack(anchor="w", pady=(4, 18))
        else:
            tk.Frame(self, bg=BG, height=16).pack()


class DashboardPage(BasePage):
    def __init__(self, app: "PGEApp"):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title(APP_NAME, "Workshop Creator for Puck + Toaster's Reskin Loader")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = Card(body)
        right.grid(row=0, column=1, sticky="nsew", padx=(0, 0))

        creator = Card(left)
        creator.pack(fill="x")
        tk.Label(creator, text="▱  CREATE NEW PACK", bg=PANEL, fg=TEXT, font=(FONT, 20, "bold")).pack(anchor="w", padx=26, pady=(24, 4))
        tk.Label(creator, text="Drop your files here", bg=PANEL, fg=MUTED, font=(FONT, 14)).pack(anchor="w", padx=58)

        self.drop = tk.Frame(creator, bg=PANEL_2, highlightthickness=1, highlightbackground="#777")
        self.drop.pack(fill="x", padx=26, pady=22, ipady=34)
        tk.Label(self.drop, text="☁", bg=PANEL_2, fg="#cfcfcf", font=(FONT, 46)).pack()
        tk.Label(self.drop, text="Drag & drop files or folders", bg=PANEL_2, fg=TEXT, font=(FONT, 12, "bold")).pack()
        tk.Label(self.drop, text="or click to browse from your computer", bg=PANEL_2, fg=MUTED, font=(FONT, 10)).pack(pady=(4, 0))
        for widget in (self.drop, *self.drop.winfo_children()):
            widget.bind("<Button-1>", lambda _e: self.app.import_files())
            widget.configure(cursor="hand2")
        self._enable_windows_drop()

        tags = tk.Frame(creator, bg=PANEL)
        tags.pack(fill="x", padx=26, pady=(0, 14))
        tk.Label(tags, text="Supported inputs:", bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
        row = tk.Frame(tags, bg=PANEL)
        row.pack(anchor="w", pady=6)
        for value in ("png", "jpg", "textures", "asset bundles", "json", "ready folders"):
            tk.Label(row, text=value, bg=PANEL, fg=TEXT, font=(FONT, 9), padx=12, pady=5,
                     highlightthickness=1, highlightbackground=BORDER).pack(side="left", padx=(0, 8))
        tk.Label(creator, text="We'll automatically scan, detect and organize supported game resources.",
                 bg=PANEL, fg=MUTED, font=(FONT, 9), wraplength=620, justify="left").pack(anchor="w", padx=26, pady=(0, 20))

        categories = Card(left)
        categories.pack(fill="x", pady=(12, 0))
        tk.Label(categories, text="▦  AUTO-DETECTED CATEGORIES", bg=PANEL, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w", padx=26, pady=(18, 10))
        grid = tk.Frame(categories, bg=PANEL)
        grid.pack(fill="x", padx=26, pady=(0, 18))
        for col in range(2):
            grid.grid_columnconfigure(col, weight=1)
        items = [("♙", "Jersey", "Jersey"), ("❄", "Ice", "Ice"), ("◉", "Helmet", "Helmet"),
                 ("⌂", "Arena", "Arena"), ("⌁", "Stick", "Stick"), ("✥", "Goalie Equipment", "Goalie Equipment"),
                 ("◒", "Puck", "Puck"), ("◇", "Other", "Other")]
        counts = self.app.category_counts()
        for i, (icon, label, key) in enumerate(items):
            holder = tk.Frame(grid, bg=PANEL)
            holder.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 30), pady=8)
            tk.Label(holder, text=icon, bg=PANEL, fg=TEXT, font=(FONT, 15)).pack(side="left")
            tk.Label(holder, text=label, bg=PANEL, fg=TEXT, font=(FONT, 10)).pack(side="left", padx=10)
            tk.Label(holder, text=str(counts.get(key, 0)), bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(side="right")

        tk.Label(right, text="◉  PACK PREVIEW", bg=PANEL, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w", padx=24, pady=(24, 18))
        summary = tk.Frame(right, bg=PANEL)
        summary.pack(fill="x", padx=24)
        project = self.app.current_project
        values = [
            ("Name", project.name if project else "—"),
            ("Author", project.author if project else "—"),
            ("Files count", str(len(project.resources)) if project else "—"),
            ("Detected resources", str(sum(1 for r in project.resources if r.type != "additional")) if project else "—"),
            ("Validation status", self.app.validation_status()),
        ]
        for label, value in values:
            row = tk.Frame(summary, bg=PANEL)
            row.pack(fill="x", pady=5)
            tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(side="left")
            tk.Label(row, text=value, bg=PANEL, fg=TEXT, font=(FONT, 10)).pack(side="right")
        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", padx=24, pady=20)
        tk.Label(right, text="▱", bg=PANEL, fg=DIM, font=(FONT, 58)).pack(expand=True)
        tk.Label(right, text="No files loaded yet" if not project or not project.resources else "Pack files are ready",
                 bg=PANEL, fg=TEXT, font=(FONT, 14, "bold")).pack()
        tk.Label(right, text="Drop files or folders on the left\nto build your Workshop pack.",
                 bg=PANEL, fg=MUTED, font=(FONT, 10), justify="center").pack(pady=(10, 40))

        actions = Card(self)
        actions.pack(fill="x", pady=(12, 0))
        FlatButton(actions, "▱  Create New Pack", self.app.new_project, primary=True).pack(side="left", fill="x", expand=True, padx=(20, 8), pady=14)
        FlatButton(actions, "▱  Open Project", self.app.open_project_dialog).pack(side="left", fill="x", expand=True, padx=8, pady=14)
        FlatButton(actions, "⇧  Import Folder", self.app.import_folder).pack(side="left", fill="x", expand=True, padx=8, pady=14)
        validate = FlatButton(actions, "◇  Validate Pack", self.app.show_validation)
        validate.pack(side="left", fill="x", expand=True, padx=(8, 20), pady=14)
        if not project:
            validate.configure(state="disabled")

    def _enable_windows_drop(self):
        if os.name != "nt":
            return
        try:
            import windnd
            windnd.hook_dropfiles(self.drop, func=lambda files: self.app.after(0, lambda: self.app.import_dropped(files)))
        except Exception:
            return


class PackBuilderPage(BasePage):
    def __init__(self, app: "PGEApp"):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title("Pack Builder", "Review auto-detected assets, change their type, and build the pack.")
        project = app.current_project
        if not project:
            self.empty()
            return
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 12))
        tk.Label(top, text="Pack name", bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
        self.name_var = tk.StringVar(value=project.name)
        name = tk.Entry(top, textvariable=self.name_var, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                        font=(FONT, 11), highlightthickness=1, highlightbackground=BORDER, width=34)
        name.pack(side="left", padx=12, ipady=8)
        name.bind("<FocusOut>", lambda _e: self._save_name())
        FlatButton(top, "+ Add files", app.import_files).pack(side="right")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=4)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)
        left = Card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")

        scroll = ScrollFrame(left, PANEL)
        scroll.pack(fill="both", expand=True, padx=12, pady=12)
        categories = ["Jersey", "Helmet", "Stick", "Goalie Equipment", "Puck", "Ice", "Arena", "Preset", "Other"]
        grouped = {category: [r for r in project.resources if r.category == category] for category in categories}
        for category, resources in grouped.items():
            if not resources:
                continue
            header = tk.Frame(scroll.inner, bg=PANEL_2, highlightthickness=1, highlightbackground=BORDER)
            header.pack(fill="x", pady=(0, 4))
            tk.Label(header, text=category.upper(), bg=PANEL_2, fg=TEXT, font=(FONT, 11, "bold")).pack(side="left", padx=14, pady=10)
            tk.Label(header, text=f"{len(resources)} files", bg=PANEL_2, fg=MUTED, font=(FONT, 9)).pack(side="right", padx=14)
            for resource in resources:
                self.resource_row(scroll.inner, resource)

        summary = Card(right)
        summary.pack(fill="x")
        tk.Label(summary, text="◇  PACK SUMMARY", bg=PANEL, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w", padx=22, pady=(20, 14))
        for label, value in (("Pack Name", project.name), ("Author", project.author),
                             ("Total Files", str(len(project.resources))),
                             ("Detected Resources", str(sum(r.type != "additional" for r in project.resources)))):
            row = tk.Frame(summary, bg=PANEL)
            row.pack(fill="x", padx=22, pady=6)
            tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(side="left")
            tk.Label(row, text=value, bg=PANEL, fg=TEXT, font=(FONT, 10)).pack(side="right")
        issues = validate_project(project)
        status_color = ERROR if any(i.level == "error" for i in issues) else SUCCESS
        status_text = "Needs attention" if any(i.level == "error" for i in issues) else "Ready"
        tk.Frame(summary, height=1, bg=BORDER).pack(fill="x", padx=22, pady=14)
        tk.Label(summary, text=f"●  {status_text}", bg=PANEL, fg=status_color, font=(FONT, 10, "bold")).pack(anchor="e", padx=22, pady=(0, 18))

        info = Card(right)
        info.pack(fill="both", expand=True, pady=(12, 0))
        tk.Label(info, text="ⓘ  AUTO-CATEGORIZATION", bg=PANEL, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w", padx=22, pady=(20, 14))
        text = "Files are classified from their names, folders, and extensions. Review low-confidence items before building. Asset bundles are placed in AssetBundles and require SceneryChanger."
        tk.Label(info, text=text, bg=PANEL, fg=MUTED, font=(FONT, 10), wraplength=330, justify="left").pack(anchor="w", padx=22)
        FlatButton(info, "View generated JSON", self.app.show_manifest).pack(anchor="w", padx=22, pady=22)

        actions = tk.Frame(self, bg=BG)
        actions.pack(fill="x", pady=(12, 0))
        FlatButton(actions, "◇  BUILD PACK", self._build, primary=True).pack(side="left", fill="x", expand=True, padx=(0, 6))
        FlatButton(actions, "Install locally", self._install).pack(side="left", fill="x", expand=True, padx=6)
        FlatButton(actions, "Export ZIP", self._export).pack(side="left", fill="x", expand=True, padx=(6, 0))

    def empty(self):
        card = Card(self)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="No active project", bg=PANEL, fg=TEXT, font=(FONT, 18, "bold")).pack(pady=(180, 12))
        FlatButton(card, "Create New Pack", self.app.new_project, primary=True).pack()

    def resource_row(self, parent, resource: Resource):
        row = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        row.pack(fill="x", pady=2)
        tk.Label(row, text="▣", bg=PANEL, fg=TEXT, font=(FONT, 18), width=3).pack(side="left", padx=(4, 0), pady=8)
        names = tk.Frame(row, bg=PANEL)
        names.pack(side="left", fill="x", expand=True)
        tk.Label(names, text=Path(resource.source_path).name, bg=PANEL, fg=TEXT, font=(FONT, 10, "bold"), anchor="w").pack(fill="x")
        tk.Label(names, text=f"{human_size(resource.size)}  •  confidence {int(resource.confidence * 100)}%",
                 bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w").pack(fill="x")
        type_var = tk.StringVar(value=resource.type)
        combo = ttk.Combobox(row, textvariable=type_var, values=TYPE_OPTIONS, state="readonly", width=23)
        combo.pack(side="left", padx=10)
        combo.bind("<<ComboboxSelected>>", lambda _e, r=resource, v=type_var: self._change_type(r, v.get()))
        status = "Auto detected" if resource.status == "ready" else "Review"
        tk.Label(row, text=status, bg=PANEL, fg=SUCCESS if resource.status == "ready" else WARNING,
                 font=(FONT, 9), width=13).pack(side="left")
        FlatButton(row, "Remove", lambda rid=resource.id: self._remove(rid), padx=10, pady=6).pack(side="right", padx=8)

    def _save_name(self):
        if self.app.current_project:
            self.app.current_project.name = self.name_var.get().strip() or "Untitled Pack"
            self.app.save_project()

    def _change_type(self, resource: Resource, value: str):
        resource.type = value
        resource.status = "ready"
        resource.category = next((k for k, values in {
            "Jersey": {"jersey_torso", "jersey_groin"}, "Helmet": {"helmet"},
            "Stick": {"stick_attacker", "tape_attacker_blade", "tape_attacker_shaft"},
            "Goalie Equipment": {"goalie_mask", "legpad", "stick_goalie", "tape_goalie_blade", "tape_goalie_shaft"},
            "Puck": {"puck"}, "Ice": {"rink_ice"}, "Arena": {"net", "arena_bundle", "arena_manifest"},
            "Preset": {"preset"}, "Other": {"additional"},
        }.items() if value in values), "Other")
        folder = "textures" if value in RESKIN_TYPES else "AssetBundles" if value.startswith("arena_") else "presets" if value == "preset" else "additional"
        resource.relative_path = f"{folder}/{Path(resource.source_path).name}"
        self.app.save_project()
        self.app.show_page("builder")

    def _remove(self, resource_id: str):
        if self.app.current_project and messagebox.askyesno("Remove file", "Remove this file from the project?"):
            self.app.service.remove_resource(self.app.current_project, resource_id)
            self.app.show_page("builder")

    def _build(self):
        project = self.app.current_project
        if not project:
            return
        issues = validate_project(project)
        errors = [i for i in issues if i.level == "error"]
        if errors:
            self.app.show_validation()
            return
        path = self.app.service.build(project)
        self.app.toast(f"Pack built: {path}")

    def _install(self):
        self.app.install_local()

    def _export(self):
        self.app.export_zip()


class PublishPage(BasePage):
    def __init__(self, app: "PGEApp"):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title("Workshop Publish", "Prepare your Steam Workshop listing")
        project = app.current_project
        if not project:
            self.empty()
            return
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)
        left = Card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = Card(body)
        right.grid(row=0, column=1, sticky="nsew")
        form = tk.Frame(left, bg=PANEL)
        form.pack(fill="both", expand=True, padx=24, pady=20)
        self.title_var = tk.StringVar(value=project.name)
        self.author_var = tk.StringVar(value=project.author)
        self.tags_var = tk.StringVar(value=", ".join(project.tags))
        self.visibility_var = tk.StringVar(value=project.visibility)
        self.change_var = tk.StringVar(value=project.change_note)
        self._field(form, "Title", self.title_var)
        self._field(form, "Author", self.author_var)
        tk.Label(form, text="Description", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(10, 6))
        self.description = tk.Text(form, height=6, bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief="flat",
                                   font=(FONT, 10), wrap="word", highlightthickness=1, highlightbackground=BORDER)
        self.description.pack(fill="x")
        self.description.insert("1.0", project.description)
        tk.Label(form, text="Preview Image", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(14, 6))
        preview = tk.Frame(form, bg=PANEL_2, highlightthickness=1, highlightbackground="#777")
        preview.pack(fill="x", ipady=12)
        self.preview_label = tk.Label(preview, text=Path(project.preview_image).name if project.preview_image else "Choose PNG or JPG preview",
                                      bg=PANEL_2, fg=TEXT, font=(FONT, 10))
        self.preview_label.pack(side="left", padx=16)
        FlatButton(preview, "Change Image", self._choose_preview, padx=12, pady=7).pack(side="right", padx=12)
        tk.Label(form, text="Visibility", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(14, 6))
        visibility = tk.Frame(form, bg=PANEL)
        visibility.pack(fill="x")
        for value, label in (("public", "Public"), ("friends", "Friends"), ("private", "Private"), ("unlisted", "Unlisted")):
            tk.Radiobutton(visibility, text=label, variable=self.visibility_var, value=value, bg=PANEL, fg=TEXT,
                           activebackground=PANEL, activeforeground=TEXT, selectcolor=PANEL_2,
                           font=(FONT, 10)).pack(side="left", padx=(0, 16))
        self._field(form, "Tags (comma separated)", self.tags_var)
        self._field(form, "Change note", self.change_var)

        tk.Label(right, text="◇  PACK SUMMARY", bg=PANEL, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w", padx=24, pady=(22, 16))
        total = sum(r.size for r in project.resources)
        for label, value in (("Title", project.name), ("Author", project.author), ("Files", str(len(project.resources))),
                             ("File Size", human_size(total)), ("Workshop ID", project.published_file_id or "0")):
            row = tk.Frame(right, bg=PANEL)
            row.pack(fill="x", padx=24, pady=6)
            tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(side="left")
            tk.Label(row, text=value, bg=PANEL, fg=TEXT, font=(FONT, 10), wraplength=180).pack(side="right")
        tk.Frame(right, bg=BORDER, height=1).pack(fill="x", padx=24, pady=18)
        issues = validate_project(project, for_workshop=True)
        tk.Label(right, text="VALIDATION CHECKLIST", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", padx=24)
        checks = [
            (bool(project.name.strip()), "Title is set"),
            (bool(project.description.strip()), "Description is set"),
            (bool(project.preview_image), "Preview image is set"),
            (bool(project.tags), "At least one tag is set"),
            (bool(project.resources), "Pack has detected resources"),
            (not any(i.level == "error" for i in issues), "No validation errors"),
        ]
        for ok, label in checks:
            tk.Label(right, text=f"{'✓' if ok else '○'}  {label}", bg=PANEL, fg=SUCCESS if ok else MUTED,
                     font=(FONT, 10)).pack(anchor="w", padx=24, pady=5)
        verdict = tk.Frame(right, bg=PANEL_2, highlightthickness=1, highlightbackground=BORDER)
        verdict.pack(fill="x", padx=24, pady=22)
        error_count = len([i for i in issues if i.level == "error"])
        tk.Label(verdict, text="✓  All good!" if not error_count else f"!  {error_count} errors",
                 bg=PANEL_2, fg=SUCCESS if not error_count else ERROR, font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(verdict, text="Your pack is ready to publish." if not error_count else "Resolve errors before publishing.",
                 bg=PANEL_2, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=16, pady=(0, 12))
        actions = tk.Frame(self, bg=BG)
        actions.pack(fill="x", pady=(12, 0))
        caption = "UPDATE STEAM WORKSHOP" if project.published_file_id not in ("", "0") else "PUBLISH TO STEAM WORKSHOP"
        FlatButton(actions, f"⇧  {caption}", self._publish, primary=True).pack(side="left", fill="x", expand=True, padx=(0, 6))
        FlatButton(actions, "Save Draft", self._save).pack(side="left", padx=(6, 0))

    def empty(self):
        card = Card(self)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="Create or open a project first", bg=PANEL, fg=TEXT, font=(FONT, 18, "bold")).pack(pady=(190, 14))
        FlatButton(card, "Create New Pack", self.app.new_project, primary=True).pack()

    def _field(self, parent, label, variable):
        tk.Label(parent, text=label, bg=PANEL, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w", pady=(8, 6))
        entry = tk.Entry(parent, textvariable=variable, bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief="flat",
                         font=(FONT, 10), highlightthickness=1, highlightbackground=BORDER)
        entry.pack(fill="x", ipady=8)

    def _choose_preview(self):
        path = filedialog.askopenfilename(title="Select Workshop preview", filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if path and self.app.current_project:
            self.app.current_project.preview_image = path
            self.preview_label.configure(text=Path(path).name)
            self._save()

    def _save(self):
        project = self.app.current_project
        if not project:
            return
        project.name = self.title_var.get().strip() or "Untitled Pack"
        project.author = self.author_var.get().strip() or "PGE Community"
        project.description = self.description.get("1.0", "end").strip()
        project.tags = [item.strip() for item in self.tags_var.get().split(",") if item.strip()]
        project.visibility = self.visibility_var.get()
        project.change_note = self.change_var.get().strip() or "Updated from Puck General Events"
        self.app.save_project()
        self.app.toast("Draft saved")

    def _publish(self):
        self._save()
        self.app.publish_current_project()


class ProjectsPage(BasePage):
    def __init__(self, app: "PGEApp"):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title("Projects", "My Packs")
        toolbar = tk.Frame(self, bg=BG)
        toolbar.pack(fill="x", pady=(0, 14))
        FlatButton(toolbar, "+ New Pack", app.new_project, primary=True).pack(side="left")
        FlatButton(toolbar, "Import Existing Project", app.open_project_dialog).pack(side="left", padx=8)
        FlatButton(toolbar, "Refresh", lambda: app.show_page("projects")).pack(side="right")
        projects = app.service.list_projects()
        if not projects:
            empty = Card(self)
            empty.pack(fill="both", expand=True)
            tk.Label(empty, text="▱", bg=PANEL, fg=DIM, font=(FONT, 64)).pack(pady=(140, 20))
            tk.Label(empty, text="No projects yet", bg=PANEL, fg=TEXT, font=(FONT, 19, "bold")).pack()
            tk.Label(empty, text="Your created packs will appear here.", bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(pady=8)
            FlatButton(empty, "Create New Pack", app.new_project, primary=True).pack(pady=16)
            return
        scroll = ScrollFrame(self, BG)
        scroll.pack(fill="both", expand=True)
        for project in projects:
            row = Card(scroll.inner)
            row.pack(fill="x", pady=5)
            tk.Label(row, text="▱", bg=PANEL, fg=TEXT, font=(FONT, 24)).pack(side="left", padx=18, pady=16)
            main = tk.Frame(row, bg=PANEL)
            main.pack(side="left", fill="x", expand=True)
            tk.Label(main, text=project.name, bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"), anchor="w").pack(fill="x")
            tk.Label(main, text=f"v{project.version}  •  {len(project.resources)} files  •  modified {project.modified_at[:10]}",
                     bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x")
            status = "Published" if project.published_file_id not in ("", "0") else "Draft"
            tk.Label(row, text=f"●  {status}", bg=PANEL, fg=SUCCESS if status == "Published" else MUTED,
                     font=(FONT, 10)).pack(side="left", padx=20)
            FlatButton(row, "Open", lambda p=project: app.open_project(p)).pack(side="right", padx=16)


class SettingsPage(BasePage):
    def __init__(self, app: "PGEApp"):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title("Settings", "Minimal configuration")
        self.vars: dict[str, tk.StringVar] = {}
        values = [
            ("Steam Path", "steam_path", "Path to Steam installation"),
            ("Game Path", "game_path", "Path to Puck installation"),
            ("Local Reskin Path", "local_reskin_path", "Where local packs are installed"),
            ("Workshop Path", "workshop_path", "Steam Workshop content for Puck"),
            ("Projects Path", "projects_path", "Where editable projects are stored"),
            ("SteamCMD Path", "steamcmd_path", "Internal Workshop uploader executable"),
        ]
        for title, key, subtitle in values:
            card = Card(self)
            card.pack(fill="x", pady=5)
            icon = tk.Label(card, text="▱", bg=PANEL, fg=TEXT, font=(FONT, 23))
            icon.pack(side="left", padx=18)
            info = tk.Frame(card, bg=PANEL, width=280)
            info.pack(side="left", padx=(0, 20), pady=14)
            tk.Label(info, text=title, bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"), anchor="w").pack(fill="x")
            tk.Label(info, text=subtitle, bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x")
            variable = tk.StringVar(value=getattr(app.settings, key))
            self.vars[key] = variable
            entry = tk.Entry(card, textvariable=variable, bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief="flat",
                             font=(FONT, 10), highlightthickness=1, highlightbackground=BORDER)
            entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
            FlatButton(card, "Browse", lambda k=key, v=variable: self._browse(k, v), padx=13, pady=7).pack(side="right", padx=(0, 18))
        account = Card(self)
        account.pack(fill="x", pady=5)
        tk.Label(account, text="Steam Username", bg=PANEL, fg=TEXT, font=(FONT, 12, "bold")).pack(side="left", padx=20, pady=18)
        self.vars["steam_username"] = tk.StringVar(value=app.settings.steam_username)
        tk.Entry(account, textvariable=self.vars["steam_username"], bg=PANEL_2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", highlightthickness=1, highlightbackground=BORDER, font=(FONT, 10)).pack(side="right", padx=20, ipady=8)
        actions = tk.Frame(self, bg=BG)
        actions.pack(fill="x", pady=(12, 0))
        FlatButton(actions, "Save Changes", self._save, primary=True).pack(side="left")
        FlatButton(actions, "Auto-detect Paths", self._discover).pack(side="left", padx=8)
        FlatButton(actions, "Install SteamCMD", self._install_steamcmd).pack(side="right")

    def _browse(self, key: str, variable: tk.StringVar):
        if key == "steamcmd_path":
            path = filedialog.askopenfilename(title="Select steamcmd.exe", filetypes=[("SteamCMD", "steamcmd.exe"), ("All", "*.*")])
        else:
            path = filedialog.askdirectory(title=f"Select {key}")
        if path:
            variable.set(path)

    def _save(self):
        for key, variable in self.vars.items():
            setattr(self.app.settings, key, variable.get().strip())
        self.app.settings_store.save(self.app.settings)
        self.app.refresh_service()
        self.app.toast("Settings saved")

    def _discover(self):
        self.app.settings = discover(self.app.settings)
        self.app.settings_store.save(self.app.settings)
        self.app.show_page("settings")
        self.app.toast("Paths auto-detected")

    def _install_steamcmd(self):
        target = Path(self.app.settings.projects_path).parent / "Tools" / "steamcmd"
        progress = ProgressDialog(self.app, "Installing SteamCMD")
        def task():
            try:
                exe = install_steamcmd(target, lambda text: self.app.after(0, lambda: progress.add_line(text)))
                self.app.settings.steamcmd_path = str(exe)
                self.app.settings_store.save(self.app.settings)
                self.app.after(0, lambda: (progress.finish("SteamCMD installed"), self.app.show_page("settings")))
            except Exception as exc:
                self.app.after(0, lambda: progress.fail(str(exc)))
        threading.Thread(target=task, daemon=True).start()


class SuccessPage(BasePage):
    def __init__(self, app: "PGEApp", project: Project):
        super().__init__(app)
        self.pack(fill="both", expand=True, padx=28, pady=22)
        self.title(APP_NAME, "Workshop Creator for Puck + Toaster's Reskin Loader")
        card = Card(self)
        card.pack(fill="both", expand=True)
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(expand=True)
        tk.Label(inner, text="✓", bg=PANEL, fg=TEXT, font=(FONT, 70)).pack()
        tk.Label(inner, text="Published successfully", bg=PANEL, fg=TEXT, font=(FONT, 22, "bold")).pack(pady=(8, 4))
        tk.Label(inner, text="Your pack is now live on the Steam Workshop.", bg=PANEL, fg=MUTED, font=(FONT, 11)).pack()
        box = tk.Frame(inner, bg=PANEL_2, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="x", pady=28, ipady=12)
        tk.Label(box, text=f"Workshop ID\n{project.published_file_id}", bg=PANEL_2, fg=TEXT,
                 font=(FONT, 11), justify="left").pack(side="left", padx=20)
        FlatButton(box, "Copy ID", lambda: app.copy_text(project.published_file_id)).pack(side="right", padx=16)
        actions = tk.Frame(inner, bg=PANEL)
        actions.pack()
        FlatButton(actions, "Open Workshop Page", lambda: webbrowser.open(f"https://steamcommunity.com/sharedfiles/filedetails/?id={project.published_file_id}"), primary=True).pack(side="left", padx=5)
        FlatButton(actions, "Back to Dashboard", lambda: app.show_page("dashboard")).pack(side="left", padx=5)


class ProgressDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, title: str):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=BG)
        self.geometry("680x430")
        self.transient(parent)
        self.grab_set()
        tk.Label(self, text=title, bg=BG, fg=TEXT, font=(FONT, 17, "bold")).pack(anchor="w", padx=22, pady=(20, 10))
        self.status = tk.Label(self, text="Working…", bg=BG, fg=MUTED, font=(FONT, 10))
        self.status.pack(anchor="w", padx=22)
        self.log = tk.Text(self, bg=PANEL, fg="#d8d8d8", insertbackground=TEXT, relief="flat", font=("Consolas", 9),
                           highlightthickness=1, highlightbackground=BORDER, state="disabled")
        self.log.pack(fill="both", expand=True, padx=22, pady=14)
        self.close_btn = FlatButton(self, "Close", self.destroy)
        self.close_btn.pack(anchor="e", padx=22, pady=(0, 18))
        self.close_btn.configure(state="disabled")

    def add_line(self, text: str):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def finish(self, text: str):
        self.status.configure(text=text, fg=SUCCESS)
        self.close_btn.configure(state="normal")

    def fail(self, text: str):
        self.status.configure(text=text, fg=ERROR)
        self.add_line(text)
        self.close_btn.configure(state="normal")


class PGEApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.settings_store = SettingsStore()
        self.settings = discover(self.settings_store.load())
        self.settings_store.save(self.settings)
        self.service = ProjectService(self.settings.projects_path)
        self.current_project: Project | None = None
        self.pages: dict[str, type[BasePage]] = {
            "dashboard": DashboardPage,
            "builder": PackBuilderPage,
            "publish": PublishPage,
            "projects": ProjectsPage,
            "settings": SettingsPage,
        }
        self.nav_buttons: dict[str, tk.Button] = {}
        self.active_page = "dashboard"
        self.configure(bg=BG)
        self.geometry("1536x960")
        self.minsize(1100, 700)
        self.title(APP_NAME)
        if os.name == "nt" and os.environ.get("PGE_NATIVE_TITLEBAR") != "1":
            self.overrideredirect(True)
        self._drag_origin = None
        self._configure_ttk()
        self._build_window()
        self.bind("<Control-n>", lambda _e: self.new_project())
        self.bind("<Control-o>", lambda _e: self.open_project_dialog())
        self.bind("<Control-s>", lambda _e: self.save_project())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        recent = self.service.list_projects()
        if recent:
            self.current_project = recent[0]
        self.show_page("dashboard")

    def _configure_ttk(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCombobox", fieldbackground=PANEL_2, background=PANEL_2, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                        padding=7, font=(FONT, 9))
        style.map("TCombobox", fieldbackground=[("readonly", PANEL_2)], foreground=[("readonly", TEXT)])

    def _build_window(self):
        titlebar = tk.Frame(self, bg="#0d0d0d", height=38, highlightthickness=1, highlightbackground=BORDER)
        titlebar.pack(fill="x")
        titlebar.pack_propagate(False)
        tk.Label(titlebar, text=APP_NAME, bg="#0d0d0d", fg=MUTED, font=(FONT, 9)).pack(side="left", padx=14)
        titlebar.bind("<ButtonPress-1>", self._start_drag)
        titlebar.bind("<B1-Motion>", self._drag)
        controls = tk.Frame(titlebar, bg="#0d0d0d")
        controls.pack(side="right", fill="y")
        for text, command in (("—", self.iconify), ("□", self._toggle_maximize), ("×", self.destroy)):
            button = tk.Button(controls, text=text, command=command, bg="#0d0d0d", fg=TEXT,
                               activebackground=PANEL_2, activeforeground=TEXT, relief="flat", bd=0,
                               font=(FONT, 12), width=5)
            button.pack(side="left", fill="y")
        shell = tk.Frame(self, bg=BG)
        shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, bg="#0c0c0c", width=262, highlightthickness=1, highlightbackground=BORDER)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.content = tk.Frame(shell, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        self._build_sidebar()
        self.toast_label = tk.Label(self, text="", bg=PANEL_2, fg=TEXT, font=(FONT, 10), padx=16, pady=9)

    def _build_sidebar(self):
        logo_path = Path(__file__).resolve().parents[2] / "assets" / "logo.png"
        try:
            image = Image.open(logo_path).convert("RGB")
            image.thumbnail((130, 150))
            self.logo_image = ImageTk.PhotoImage(image)
            tk.Label(self.sidebar, image=self.logo_image, bg="#0c0c0c").pack(pady=(24, 28))
        except Exception:
            tk.Label(self.sidebar, text="P\nG E", bg=WHITE, fg=BLACK, font=(FONT, 28, "bold"), width=5, height=3).pack(pady=(24, 28))
        nav = [("dashboard", "⌂  Dashboard"), ("builder", "◇  Pack Builder"), ("publish", "⇧  Workshop Publish"), ("projects", "▱  Projects")]
        for key, text in nav:
            self._nav_button(key, text)
        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=20, pady=16)
        self._nav_button("settings", "⚙  Settings")
        bottom = tk.Frame(self.sidebar, bg="#0c0c0c")
        bottom.pack(side="bottom", fill="x", padx=22, pady=22)
        tk.Label(bottom, text=f"{APP_NAME}\nv{__version__}", bg="#0c0c0c", fg=MUTED, font=(FONT, 9), justify="left").pack(anchor="w")
        tk.Label(bottom, text="✓  Ready", bg="#0c0c0c", fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(14, 0))

    def _nav_button(self, key: str, text: str):
        button = tk.Button(self.sidebar, text=text, command=lambda: self.show_page(key), bg="#0c0c0c", fg=TEXT,
                           activebackground=PANEL_2, activeforeground=TEXT, relief="flat", bd=0,
                           font=(FONT, 11), anchor="w", padx=22, pady=13, cursor="hand2")
        button.pack(fill="x", padx=18, pady=2)
        self.nav_buttons[key] = button

    def _start_drag(self, event):
        self._drag_origin = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag(self, event):
        if self._drag_origin:
            x = event.x_root - self._drag_origin[0]
            y = event.y_root - self._drag_origin[1]
            self.geometry(f"+{x}+{y}")

    def _toggle_maximize(self):
        try:
            if self.state() == "zoomed":
                self.state("normal")
            else:
                self.state("zoomed")
        except tk.TclError:
            pass

    def show_page(self, name: str):
        for child in self.content.winfo_children():
            child.destroy()
        for key, button in self.nav_buttons.items():
            button.configure(bg=PANEL_2 if key == name else "#0c0c0c")
        self.active_page = name
        page_class = self.pages[name]
        page_class(self)

    def new_project(self):
        name = simpledialog.askstring("New Pack", "Pack name:", initialvalue="New Reskin Pack", parent=self)
        if not name:
            return
        self.current_project = self.service.new_project(name.strip(), self.settings.default_author)
        self.show_page("dashboard")
        self.import_files()

    def import_files(self):
        paths = filedialog.askopenfilenames(title="Select textures, presets or AssetBundles",
                                            filetypes=[("Supported", "*.png *.jpg *.jpeg *.json *.unity3d *.abx *.manifest"), ("All files", "*.*")])
        if paths:
            self.import_dropped(list(paths))

    def import_folder(self):
        path = filedialog.askdirectory(title="Import folder")
        if path:
            self.import_dropped([path])

    def import_dropped(self, files):
        paths = [os.fsdecode(item) if isinstance(item, bytes) else str(item) for item in files]
        if not self.current_project:
            first = Path(paths[0])
            name = first.stem if first.is_file() else first.name
            self.current_project = self.service.new_project(name or "New Reskin Pack", self.settings.default_author)
        try:
            added = self.service.import_paths(self.current_project, paths)
            self.toast(f"Imported {len(added)} files")
            self.show_page("builder")
        except Exception as exc:
            messagebox.showerror("Import failed", str(exc), parent=self)

    def open_project_dialog(self):
        path = filedialog.askopenfilename(title="Open project", filetypes=[("PGE Project", "project.json"), ("JSON", "*.json")])
        if path:
            try:
                self.open_project(self.service.load(path))
            except Exception as exc:
                messagebox.showerror("Open failed", str(exc), parent=self)

    def open_project(self, project: Project):
        self.current_project = project
        self.show_page("builder")

    def save_project(self):
        if self.current_project:
            self.service.save(self.current_project)
            self.toast("Project saved")

    def refresh_service(self):
        self.service = ProjectService(self.settings.projects_path)

    def category_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        if self.current_project:
            for resource in self.current_project.resources:
                counts[resource.category] = counts.get(resource.category, 0) + 1
        return counts

    def validation_status(self) -> str:
        if not self.current_project:
            return "—"
        issues = validate_project(self.current_project)
        return "Issues" if any(i.level == "error" for i in issues) else "Ready"

    def show_validation(self):
        project = self.current_project
        if not project:
            return
        issues = validate_project(project)
        window = tk.Toplevel(self)
        window.title("Validation")
        window.geometry("720x520")
        window.configure(bg=BG)
        tk.Label(window, text="Pack Validation", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w", padx=22, pady=(20, 10))
        if not issues:
            tk.Label(window, text="✓  No issues found. The pack is ready.", bg=BG, fg=SUCCESS, font=(FONT, 12)).pack(anchor="w", padx=22, pady=20)
        else:
            scroll = ScrollFrame(window, BG)
            scroll.pack(fill="both", expand=True, padx=22, pady=10)
            for issue in issues:
                color = ERROR if issue.level == "error" else WARNING if issue.level == "warning" else MUTED
                card = Card(scroll.inner)
                card.pack(fill="x", pady=4)
                tk.Label(card, text=issue.level.upper(), bg=PANEL, fg=color, font=(FONT, 9, "bold"), width=10).pack(side="left", padx=12, pady=12)
                tk.Label(card, text=issue.message, bg=PANEL, fg=TEXT, font=(FONT, 10), anchor="w", wraplength=540).pack(side="left", fill="x", expand=True)
        FlatButton(window, "Close", window.destroy, primary=True).pack(anchor="e", padx=22, pady=18)

    def show_manifest(self):
        if not self.current_project:
            return
        from pge.manifest import build_manifest
        import json
        window = tk.Toplevel(self)
        window.title("Generated reskinpack.json")
        window.geometry("760x620")
        window.configure(bg=BG)
        text = tk.Text(window, bg=PANEL, fg=TEXT, insertbackground=TEXT, font=("Consolas", 10), relief="flat",
                       highlightthickness=1, highlightbackground=BORDER)
        text.pack(fill="both", expand=True, padx=20, pady=20)
        text.insert("1.0", json.dumps(build_manifest(self.current_project), indent=2, ensure_ascii=False))
        text.configure(state="disabled")
        FlatButton(window, "Close", window.destroy, primary=True).pack(anchor="e", padx=20, pady=(0, 18))

    def install_local(self):
        if not self.current_project:
            return
        if not self.settings.local_reskin_path:
            messagebox.showwarning("Path required", "Set Local Reskin Path in Settings.", parent=self)
            self.show_page("settings")
            return
        issues = validate_project(self.current_project)
        if any(i.level == "error" for i in issues):
            self.show_validation()
            return
        try:
            destination = self.service.install_local(self.current_project, self.settings.local_reskin_path)
            messagebox.showinfo("Installed", f"Pack installed locally:\n{destination}", parent=self)
        except Exception as exc:
            messagebox.showerror("Install failed", str(exc), parent=self)

    def export_zip(self):
        if not self.current_project:
            return
        suggested = f"{self.current_project.name}-{self.current_project.version}.zip"
        path = filedialog.asksaveasfilename(title="Export pack ZIP", defaultextension=".zip", initialfile=suggested,
                                            filetypes=[("ZIP archive", "*.zip")])
        if not path:
            return
        try:
            result = self.service.export_zip(self.current_project, path)
            messagebox.showinfo("Export complete", f"Saved to:\n{result}", parent=self)
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc), parent=self)

    def publish_current_project(self):
        project = self.current_project
        if not project:
            return
        issues = validate_project(project, for_workshop=True)
        if any(i.level == "error" for i in issues):
            self.show_validation()
            return
        if not self.settings.steamcmd_path or not Path(self.settings.steamcmd_path).exists():
            if messagebox.askyesno("SteamCMD required", "SteamCMD is not installed. Open Settings to install it?", parent=self):
                self.show_page("settings")
            return
        username = simpledialog.askstring("Steam Login", "Steam account username:", initialvalue=self.settings.steam_username, parent=self)
        if not username:
            return
        password = simpledialog.askstring("Steam Login", "Password (not saved):", show="•", parent=self)
        if password is None:
            return
        self.settings.steam_username = username
        self.settings_store.save(self.settings)
        try:
            content = self.service.build(project)
        except Exception as exc:
            messagebox.showerror("Build failed", str(exc), parent=self)
            return
        dialog = ProgressDialog(self, "Publishing to Steam Workshop")
        publisher = SteamCmdPublisher(self.settings.steamcmd_path)

        def guard_prompt() -> str | None:
            result: dict[str, str | None] = {"value": None}
            event = threading.Event()
            def ask():
                result["value"] = simpledialog.askstring("Steam Guard", "Enter Steam Guard code:", parent=dialog)
                event.set()
            self.after(0, ask)
            event.wait()
            return result["value"]

        def task():
            try:
                published_id = publisher.publish(project, str(content), username, password,
                    lambda line: self.after(0, lambda l=line: dialog.add_line(l)), guard_prompt)
                self.service.save(project)
                def done():
                    dialog.finish("Published successfully")
                    dialog.destroy()
                    for child in self.content.winfo_children():
                        child.destroy()
                    SuccessPage(self, project)
                self.after(0, done)
            except SteamCmdError as exc:
                self.after(0, lambda: dialog.fail(str(exc)))
            except Exception as exc:
                self.after(0, lambda: dialog.fail(f"Unexpected error: {exc}"))
        threading.Thread(target=task, daemon=True).start()

    def copy_text(self, value: str):
        self.clipboard_clear()
        self.clipboard_append(value)
        self.toast("Copied")

    def toast(self, text: str):
        self.toast_label.configure(text=text)
        self.toast_label.place(relx=1.0, rely=1.0, anchor="se", x=-24, y=-24)
        self.after(2400, self.toast_label.place_forget)


def run():
    app = PGEApp()
    app.mainloop()
