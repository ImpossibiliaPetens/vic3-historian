"""随游戏启动：登录 Windows 后有一个极小的守候进程，看到游戏窗口便打开史官。

开关就是“启动”文件夹里的一个快捷方式；快捷方式被删，守候进程随即退出。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from . import paths, winapi

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def link() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Vic3Historian.lnk"


def _pythonw() -> str:
    p = Path(sys.executable).with_name("pythonw.exe")
    return str(p if p.exists() else sys.executable)


def enabled() -> bool:
    return link().exists()


def enable() -> None:
    env = {**os.environ, "H_LINK": str(link()), "H_EXE": _pythonw(), "H_DIR": str(paths.ROOT)}
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:H_LINK);$s.TargetPath=$env:H_EXE;"
          "$s.Arguments='-m historian guard';$s.WorkingDirectory=$env:H_DIR;$s.Description='Victoria 3 Historian';$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True, text=True, errors="replace",
                       creationflags=NO_WINDOW, timeout=60)
    if not enabled():
        raise OSError("快捷方式没有建成：" + r.stderr.strip()[-200:])
    os.startfile(link())  # 立刻开始守候，不必重新登录


def disable() -> None:
    link().unlink(missing_ok=True)


def step(seen: bool, running: bool, launch) -> bool:
    """游戏由无到有时打开一次。中途手动退出史官，本次游戏内不再自动打开。"""
    if running and not seen:
        launch()
    return running


def launch() -> None:
    subprocess.Popen([_pythonw(), "-m", "historian", "run", "--with-game"], cwd=str(paths.ROOT), creationflags=NO_WINDOW)


def guard(interval=3.0) -> int:
    if not winapi.single_instance("Vic3HistorianGuard"):
        return 0
    seen = False
    while enabled():
        seen = step(seen, bool(winapi.find_window()), launch)
        time.sleep(interval)
    return 0
