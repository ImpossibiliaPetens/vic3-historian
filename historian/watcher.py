"""盯着存档目录。发现新存档后，用一个低优先级的独立进程去解析，不抢游戏的处理器。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import paths

LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
_seq = iter(range(1, 10**9))


def list_saves(folder: Path | None = None) -> list[Path]:
    d = folder or paths.save_dir()
    out = []
    try:
        for f in d.glob("*.v3"):
            try:
                out.append((f.stat().st_mtime_ns, f))
            except OSError:
                pass
    except OSError:
        pass
    return [f for _, f in sorted(out)]


def parse_in_child(path: Path, timeout=120) -> dict:
    """返回 {"ok": True, "snapshot": …} 或 {"ok": False, "error": 说明, "binary": 是否二进制}。"""
    out = Path(tempfile.gettempdir()) / f"vic3h_{os.getpid()}_{next(_seq)}.json"
    from .brain import _python
    env = {**os.environ, "PYTHONPATH": str(paths.ROOT), "PYTHONUTF8": "1"}
    try:
        r = subprocess.run([_python(), "-m", "historian", "snap", str(path), str(out)], timeout=timeout, env=env,
                           creationflags=LOW, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(paths.ROOT))
        if out.exists():
            return json.loads(out.read_text(encoding="utf-8"))
        return {"ok": False, "error": (r.stderr or "").strip()[-300:] or "解析进程没有输出"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "解析超时"}
    except ValueError:
        return {"ok": False, "error": "解析结果损坏"}
    finally:
        out.unlink(missing_ok=True)


class Watcher(threading.Thread):
    """回调 on_event(kind, payload) 在本线程里执行：
    parsing(文件名) / snapshot(快照) / problem(说明)
    """

    def __init__(self, on_event, folder: Path | None = None, interval=2.0, parse=parse_in_child):
        super().__init__(daemon=True)
        self.on_event, self.folder, self.interval, self.parse = on_event, folder, interval, parse
        self.stop_flag = threading.Event()
        self.seen = 0  # 已处理的最新修改时间；存档轮换改名不会改变它
        self._pending: tuple | None = None
        self._tries: dict = {}

    def stop(self):
        self.stop_flag.set()

    def run(self):
        while not self.stop_flag.is_set():
            try:
                self.poll()
            except Exception as e:  # 监视线程必须活着
                self.on_event("problem", f"监视存档时出错：{type(e).__name__}: {e}")
            self.stop_flag.wait(self.interval)

    def poll(self):
        saves = list_saves(self.folder)
        if not saves:
            return
        f = saves[-1]
        try:
            st = f.stat()
        except OSError:
            return
        if st.st_mtime_ns <= self.seen or st.st_size == 0:
            return
        sig = (str(f), st.st_mtime_ns, st.st_size)
        if self._pending != sig:  # 等文件连续两次检查都不再变化，说明写完了
            self._pending = sig
            return
        self.on_event("parsing", f.name)
        r = self.parse(f)
        if r.get("ok"):
            self.seen = st.st_mtime_ns
            self._tries.clear()
            self.on_event("snapshot", r["snapshot"])
            return
        n = self._tries[sig] = self._tries.get(sig, 0) + 1
        if r.get("binary") or n >= 3:
            self.seen = st.st_mtime_ns
            self.on_event("problem", r["error"])
