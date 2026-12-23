"""把二进制存档转成文本。

自动存档不一定遵守“压缩文本”设置，铁人与云存档更是只有二进制，所以史官自己转换。
需要两样东西，都在 data 目录：对照表 tokens.txt（编号 → 字段名，由 learn 从同一局面的两种存档推出），
以及 melt.exe（首次使用时用 Windows 自带的 csc 编译 tools/melt.cs 得来）。
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from . import paths

_SRC = Path(__file__).resolve().parent.parent / "tools" / "melt.cs"
_NEED = (b"\nplayer_manager={", b"\ncountry_manager={", b"\nbuilding_manager={", b"\npops={", b"\nlaws={", b"\nstates={")


class MeltError(Exception):
    pass


def _run(args, timeout) -> str:
    r = subprocess.run([str(a) for a in args], capture_output=True, timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise MeltError((r.stderr or r.stdout).decode("utf-8", "replace")[-300:] or f"退出码 {r.returncode}")
    return r.stdout.decode("utf-8", "replace")


def _exe() -> Path:
    exe = paths.DATA_DIR / "melt.exe"
    if exe.exists() and exe.stat().st_mtime >= _SRC.stat().st_mtime:
        return exe
    csc = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.exists():
        raise MeltError("这台电脑缺少 .NET Framework 自带的编译器")
    exe.parent.mkdir(parents=True, exist_ok=True)
    tmp = exe.with_name(f"melt.{os.getpid()}.exe")
    _run([csc, "-nologo", "-optimize+", "-platform:x64", f"-out:{tmp}", _SRC], 60)
    try:
        os.replace(tmp, exe)
    except OSError:  # 另一个进程刚好也在编译
        tmp.unlink(missing_ok=True)
    return exe


def available() -> bool:
    return (paths.DATA_DIR / "tokens.txt").exists()


def to_text(body: bytes) -> bytes:
    if not available():
        raise MeltError("缺少字段对照表 data/tokens.txt")
    with tempfile.TemporaryDirectory(prefix="vic3-") as d:
        a, b = Path(d) / "in", Path(d) / "out"
        a.write_bytes(body)
        _run([_exe(), paths.DATA_DIR / "tokens.txt", a, b], 90)
        out = b.read_bytes()
    if any(k not in out for k in _NEED):
        raise MeltError("游戏更新后字段编号变了，需要重新生成对照表")
    return out


def learn(binary: Path, text: Path) -> str:
    """从同一局面的二进制与文本存档推出对照表。"""
    import re

    from .savefile import read_body
    out = paths.DATA_DIR / "tokens.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vic3-") as d:
        a, b, m, t = (Path(d) / x for x in ("a", "b", "m", "t"))
        a.write_bytes(read_body(binary))
        b.write_bytes(read_body(text).replace(b"\r\n", b"\n"))
        log = _run([_exe(), "learn", a, b, t], 120)
        _run([_exe(), t, a, m], 90)
        # 两份存档略有出入时会跳过个别区块名，按区块次序补上
        x, y = (re.findall(rb"\n(\w+)=\{\n\tdatabase=\{", f.read_bytes()) for f in (m, b))
        table = t.read_text(encoding="utf-8")
        if len(x) == len(y):
            table += "".join(f"{u[8:].decode()} {v.decode()}\n" for u, v in zip(x, y) if u != v and u.startswith(b"unknown_"))
        out.write_text(table, encoding="utf-8", newline="\n")
    return log.strip().splitlines()[-1] + f"，写入 {out}"
