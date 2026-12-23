"""路径与配置。"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = Path(os.environ.get("VIC3_HISTORIAN_DATA") or ROOT / "data")

DEFAULTS = {
    "model": "claude-haiku-5-5",
    "hotkey": "F9",
    "persona": "court",
    "auto_remarks": True,
    "min_minutes_between_remarks": 5,
    "daily_call_limit": 80,
    "game_dir": "",
    "user_dir": "",
    "opacity": 0.98,
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    p = CONFIG_DIR / "settings.json"
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def save_config(changes: dict) -> None:
    p = CONFIG_DIR / "settings.json"
    cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    cur.update(changes)
    write_json(p, cur)


def write_json(path: Path, obj, compact=False) -> None:
    """先写临时文件再替换，避免中途断电留下半个文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=None if compact else 1, separators=(",", ":") if compact else None), encoding="utf-8")
    os.replace(tmp, path)


def user_dir() -> Path:
    cfg = load_config()
    if cfg["user_dir"]:
        return Path(cfg["user_dir"])
    return Path.home() / "Documents" / "Paradox Interactive" / "Victoria 3"


def save_dir() -> Path:
    return user_dir() / "save games"


def game_dir() -> Path | None:
    cfg = load_config()
    if cfg["game_dir"]:
        return Path(cfg["game_dir"])
    libs = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam = Path(winreg.QueryValueEx(k, "SteamPath")[0])
        libs.append(steam)
        vdf = (steam / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        libs += [Path(m.replace("\\\\", "\\")) for m in re.findall(r'"path"\s+"([^"]+)"', vdf)]
    except OSError:
        pass
    for lib in libs:
        if (lib / "steamapps" / "appmanifest_529340.acf").exists():
            g = lib / "steamapps" / "common" / "Victoria 3"
            if (g / "game" / "common").exists():
                return g
    return None


def enabled_mods() -> list[Path]:
    p = user_dir() / "content_load.json"
    try:
        mods = json.loads(p.read_text(encoding="utf-8")).get("enabledMods", [])
    except (OSError, ValueError):
        return []
    return [Path(m["path"]) for m in mods if Path(m["path"]).exists()]
