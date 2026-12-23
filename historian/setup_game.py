"""让游戏把存档写成“压缩文本”格式。这是游戏自带但没有放进设置界面的选项，不影响成就与联机校验。"""
from __future__ import annotations

import json
import shutil
import subprocess

from . import paths

KEY, WANT = "save_file_format", "zip_text_all"


def game_running() -> bool:
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq victoria3.exe", "/NH"], capture_output=True, text=True,
                           errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=15)
        return "victoria3.exe" in r.stdout.lower()
    except (OSError, subprocess.TimeoutExpired):
        return False


def _file():
    return paths.user_dir() / "pdx_settings.json"


def _find(d) -> dict | None:
    """game 组里的设置项字典。"""
    g = d.get("game") if isinstance(d, dict) else None
    return g if isinstance(g, dict) else None


def current(key=KEY) -> str | None:
    try:
        g = _find(json.loads(_file().read_text(encoding="utf-8-sig")))
    except (OSError, ValueError):
        return None
    return g.get(key) if g else None


def _change(key: str, value: str) -> str:
    if game_running():
        return "游戏正在运行，它退出时会覆盖设置。请先退出游戏，再运行一次设置。"
    p = _file()
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return f"读不到游戏设置文件：{p}。请先启动过一次游戏。"
    g = _find(d)
    if g is None:
        return "游戏设置文件的结构与预期不同，未作改动。"
    bak = p.with_name("pdx_settings.史官备份.json")
    if not bak.exists():
        shutil.copy2(p, bak)
    g[key] = value
    paths.write_json(p, d)
    return f"已设置。原文件备份在 {bak}。"


def enable() -> str:
    return "存档格式已设置好，无需改动。" if current() == WANT else _change(KEY, WANT)


AUTOSAVE = {"monthly": "每月", "quarteryear": "每季", "halfyear": "每半年", "yearly": "每年"}


def autosave(value: str) -> str:
    return "已是如此，无需改动。" if (current("autosave") or "monthly") == value else _change("autosave", value)
