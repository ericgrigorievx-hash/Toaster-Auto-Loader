from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

RESKIN_TYPES = [
    "stick_attacker", "stick_goalie", "net", "puck", "rink_ice",
    "jersey_torso", "jersey_groin", "legpad", "helmet", "goalie_mask",
    "tape_attacker_blade", "tape_attacker_shaft", "tape_goalie_blade",
    "tape_goalie_shaft",
]

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
ASSET_BUNDLE_EXTENSIONS = {".unity3d", ".abx"}
PRESET_EXTENSIONS = {".json"}


@dataclass(frozen=True)
class Detection:
    type: str
    category: str
    confidence: float
    relative_folder: str


def _has(text: str, *words: str) -> bool:
    return all(word in text for word in words)


def detect_resource(path: str | Path) -> Detection:
    p = Path(path)
    text = re.sub(r"[^a-z0-9]+", "_", p.stem.lower())
    parent = re.sub(r"[^a-z0-9]+", "_", p.parent.name.lower())
    hay = f"{parent}_{text}"
    ext = p.suffix.lower()

    if ext in ASSET_BUNDLE_EXTENSIONS or "assetbundle" in hay or _has(hay, "arena", "bundle"):
        return Detection("arena_bundle", "Arena", 0.99, "AssetBundles")
    if ext == ".manifest":
        return Detection("arena_manifest", "Arena", 0.95, "AssetBundles")
    if ext == ".json" and ("preset" in hay or parent == "presets"):
        return Detection("preset", "Preset", 0.94, "presets")
    if _has(hay, "goalie", "mask") or "goalie_mask" in hay or hay.startswith("mask_"):
        return Detection("goalie_mask", "Goalie Equipment", 0.98, "textures")
    if any(word in hay for word in ("legpad", "leg_pad", "goalie_pad", "pads_goalie", "pads")):
        return Detection("legpad", "Goalie Equipment", 0.92, "textures")
    if _has(hay, "goalie", "stick") or "stick_goalie" in hay:
        return Detection("stick_goalie", "Goalie Equipment", 0.97, "textures")
    if _has(hay, "goalie", "blade", "tape"):
        return Detection("tape_goalie_blade", "Goalie Equipment", 0.96, "textures")
    if _has(hay, "goalie", "shaft", "tape"):
        return Detection("tape_goalie_shaft", "Goalie Equipment", 0.96, "textures")
    if any(word in hay for word in ("jersey_groin", "groin", "shorts", "pants")):
        return Detection("jersey_groin", "Jersey", 0.95, "textures")
    if any(word in hay for word in ("jersey", "torso", "sweater", "uniform")):
        return Detection("jersey_torso", "Jersey", 0.93, "textures")
    if "helmet" in hay:
        return Detection("helmet", "Helmet", 0.92, "textures")
    if _has(hay, "attacker", "blade", "tape") or _has(hay, "skater", "blade", "tape"):
        return Detection("tape_attacker_blade", "Stick", 0.96, "textures")
    if _has(hay, "attacker", "shaft", "tape") or _has(hay, "skater", "shaft", "tape"):
        return Detection("tape_attacker_shaft", "Stick", 0.96, "textures")
    if "tape" in hay and "blade" in hay:
        return Detection("tape_attacker_blade", "Stick", 0.76, "textures")
    if "tape" in hay and "shaft" in hay:
        return Detection("tape_attacker_shaft", "Stick", 0.76, "textures")
    if "stick" in hay:
        return Detection("stick_attacker", "Stick", 0.85, "textures")
    if "puck" in hay:
        return Detection("puck", "Puck", 0.98, "textures")
    if any(word in hay for word in ("rink_ice", "ice_surface", "ice", "rink")):
        return Detection("rink_ice", "Ice", 0.88, "textures")
    if any(word in hay for word in ("goal_net", "net_texture", "net")):
        return Detection("net", "Arena", 0.85, "textures")
    if ext in IMAGE_EXTENSIONS:
        return Detection("additional", "Other", 0.20, "additional")
    if ext in PRESET_EXTENSIONS:
        return Detection("additional", "Other", 0.20, "additional")
    return Detection("additional", "Other", 0.05, "additional")
