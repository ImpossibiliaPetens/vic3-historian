"""在独立的用户目录里自动跑维多利亚 3，用来测 mod。不碰玩家自己的存档、设置和正在运行的游戏。

用法：python tools/vic3_test.py --until 1838.1.1 [--tag CHI] [--mod hubu ...] [--minutes 12]
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = Path(os.environ.get("VIC3_DIR", "D:/steam/steamapps/common/Victoria 3"))
SETTINGS = {
    "game": {"save_file_format": "zip_text_all", "autosave": "YEARLY"},
    "Graphics": {"display_mode": "windowed", "windowed_resolution": "1280x720", "quality": "custom", "shader_quality": "low",
                 "portrait_render_scale": "low", "mapobject_quality": "low", "bloom_quality": "low", "texture_quality": "low",
                 "anti_aliasing": "none", "max_framerate": "30"},
    "System": {"language": "l_simp_chinese"}, "Audio": {"volume.vca:/MASTER": 0, "volume.vca:/MUSIC": 0}}


def free_mb(commit=False) -> int:  # commit：连虚拟内存一起还能要多少
    import ctypes

    class S(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tf", "af", "tv", "av", "x")]
    s = S(); s.l = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return (s.af if commit else s.ap) >> 20


def shot(pid: int, out: Path) -> bool:
    """只截测试进程自己的窗口，不抢前台。"""
    import ctypes
    from ctypes import wintypes as w
    from PIL import Image
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    for f, r in ((u.GetWindowDC, w.HDC), (g.CreateCompatibleDC, w.HDC), (g.CreateCompatibleBitmap, w.HBITMAP), (g.SelectObject, w.HGDIOBJ)): f.restype = r
    g.CreateCompatibleDC.argtypes = [w.HDC]; g.CreateCompatibleBitmap.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int]
    g.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]; g.DeleteObject.argtypes = [w.HGDIOBJ]; g.DeleteDC.argtypes = [w.HDC]
    u.PrintWindow.argtypes = [w.HWND, w.HDC, ctypes.c_uint]; u.ReleaseDC.argtypes = [w.HWND, w.HDC]; u.GetWindowDC.argtypes = [w.HWND]
    g.GetDIBits.argtypes = [w.HDC, w.HBITMAP, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    best = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(h, _):
        q = w.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q)); r = w.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        if q.value == pid and u.IsWindowVisible(h) and r.right - r.left > 400: best.append((h, r.right - r.left, r.bottom - r.top))
        return True
    u.EnumWindows(each, 0)
    if not best: return False
    h, W, H = best[0]
    dc = u.GetWindowDC(h); m = g.CreateCompatibleDC(dc); b = g.CreateCompatibleBitmap(dc, W, H); g.SelectObject(m, b)
    u.PrintWindow(h, m, 2)
    head = (ctypes.c_uint32 * 10)(40, W, (-H) & 0xffffffff, 1 | 32 << 16, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(W * H * 4)
    g.GetDIBits(m, b, 0, H, buf, head, 0)
    Image.frombuffer("RGB", (W, H), buf, "raw", "BGRX", 0, 1).save(out)
    g.DeleteObject(b); g.DeleteDC(m); u.ReleaseDC(h, dc)
    return True


def aside(pid: int):
    """把测试窗口挪到屏幕外，免得被误点而暂停；照样渲染，照样能截图。"""
    import ctypes
    from ctypes import wintypes as w
    u = ctypes.WinDLL("user32")
    u.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [ctypes.c_uint]

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(h, _):
        q = w.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q)); r = w.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        if q.value == pid and u.IsWindowVisible(h) and r.right - r.left > 400 and r.left > -8000: u.SetWindowPos(h, None, -20000, 0, 0, 0, 0x4015)
        return True
    u.EnumWindows(each, 0)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--until", default="1836.6.1"); a.add_argument("--tag", default="CHI"); a.add_argument("--mod", nargs="*", default=[])
    a.add_argument("--dir", default="E:/vic3-test"); a.add_argument("--minutes", type=float, default=12)
    a.add_argument("--play", action="store_true", help="以玩家身份开局（不自动跑），用来看界面"); a.add_argument("--shots", type=int, nargs="*", default=[], help="进入游戏后第几秒截图；开局 100 秒仍未进入也从那时算起")
    a.add_argument("--keep", help="跑完把日志另存到 <dir>/runs/<名字>，免得下一轮清掉")
    a.add_argument("--first", action="store_true", help="插队，仅总设计师用")
    a.add_argument("--need", type=int, default=6000, help="空闲物理内存够这么多 MB 才开局，不足的由虚拟内存补"); a.add_argument("--wait", type=int, default=60, help="最多等内存几分钟")
    a.add_argument("--resume", type=int, default=0, help="因内存不足停下时，最多从自动存档接着跑几次")
    a.add_argument("--save", help="从这个存档接着跑，不开新局")
    a.add_argument("--min-free", type=int, default=400, help="空闲物理内存连续半分钟低于此数（MB）便停，最低 400"); a.add_argument("--arg", action="append", default=[])
    o = a.parse_args()
    d = Path(o.dir); d.mkdir(parents=True, exist_ok=True)
    lock, line = d / "lock", d / "queue"  # 一次只跑一个，内存只够这么多；先来后到
    line.mkdir(exist_ok=True)
    me = line / f"{time.time_ns() if not o.first else 0:020d}_{os.getpid()}"
    me.touch()
    try:
        while True:
            for q in line.iterdir():
                if not alive(int(q.name.split("_")[1])): q.unlink(missing_ok=True)
            if min(line.iterdir(), key=lambda q: q.name).name == me.name:
                try:
                    with open(lock, "x") as f: f.write(str(os.getpid()))
                    break
                except FileExistsError:
                    try:
                        who = lock.read_text().strip()
                        if who and not alive(int(who)) or not who and time.time() - lock.stat().st_mtime > 3600: lock.unlink(missing_ok=True); continue
                    except (FileNotFoundError, PermissionError): pass
            time.sleep(2)
    finally: me.unlink(missing_ok=True)
    try:
        t0 = time.time(); why, hb = run(o, d), b""
        for _ in range(o.resume):  # 内存不够停下的，从上一个自动存档接着跑，锁不放
            if not why.startswith("空闲内存") or not any(x.stat().st_mtime > t0 for x in (d / "save games").glob("*.v3")): break
            f = d / "logs/hb.log"; hb += f.read_bytes() if f.exists() else b""
            for _ in range(60):
                if free_mb() > o.need: break
                time.sleep(10)
            o.arg = [x for x in o.arg if x != "-continuelastsave"] + ["-continuelastsave"]
            why = run(o, d)
        if hb:
            f = d / "logs/hb.log"; f.write_bytes(hb + (f.read_bytes() if f.exists() else b""))
        if o.keep: shutil.copytree(d / "logs", d / "runs" / Path(o.keep).name, dirs_exist_ok=True)
    finally: lock.unlink(missing_ok=True)


def alive(pid: int) -> bool:
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)
    if not h: return False
    c = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
    return c.value == 259


def playing() -> bool:
    """玩家自己的游戏是否开着。再开一个实例时，先开的那个可能被关掉，所以此时不测。"""
    c = "Get-CimInstance Win32_Process -Filter \"name='victoria3.exe'\" | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", c], capture_output=True, text=True, errors="replace")
    return r.returncode != 0 or any(x.strip() and "--userdir=" not in x for x in r.stdout.splitlines())


class Tail:
    """debug.log 满 512 KB 就转存、旧的会被删，故随时把 HB 开头的各行另抄到 hb.log。"""
    def __init__(self, logs): self.logs, self.pos, self.rest = logs, 0, b""

    def step(self):
        try:
            f, old = self.logs / "debug.log", self.logs / "debug.1.log"
            if f.stat().st_size < self.pos:  # 刚转存过
                if old.exists(): self.take(old)
                self.pos = 0
            self.take(f)
        except OSError: pass  # 正在转存，下回再读

    def take(self, f):
        with open(f, "rb") as h: h.seek(self.pos); b = h.read()
        self.pos += len(b)
        *lines, self.rest = (self.rest + b).split(b"\n")
        hb = [x.rstrip(b"\r") + b"\n" for x in lines if re.search(rb"\bHB[A-Z]*\|", x)]
        if hb:
            with open(self.logs / "hb.log", "ab") as h: h.writelines(hb)


def run(o, d):
    if playing(): sys.exit("玩家自己的游戏正开着，不测。等它关了再来，切勿去关它。")
    t = time.time()
    while free_mb() < o.need or free_mb(True) < 16000:  # 差的一两个 GB 由虚拟内存补，再少就会一直换页
        if time.time() - t > o.wait * 60: sys.exit(f"等了 {o.wait} 分钟，空闲内存只有 {free_mb()} MB，不足 {o.need}，没有开局")
        time.sleep(10)
    if playing(): sys.exit("玩家自己的游戏正开着，不测。等它关了再来，切勿去关它。")
    shutil.rmtree(d / "logs", ignore_errors=True)
    if not hasattr(o, "snap"):  # 游戏会盯着 mod 文件热重载，跑着时有人改就可能崩，所以只跑快照；接着跑仍用同一份
        shutil.rmtree(d / "snap", ignore_errors=True); o.snap = []
        for i, m in enumerate(o.mod):
            src = Path(m) if os.path.isabs(m) else ROOT / "mod" / m; to = d / "snap" / f"{i}_{src.name}"
            shutil.copytree(src, to); o.snap.append(str(to))
    (d / "pdx_settings.json").write_text(json.dumps(SETTINGS), encoding="utf-8")
    (d / "content_load.json").write_text(json.dumps({"enabledMods": [{"path": m} for m in o.snap], "disabledDLC": [], "enabledUGC": []}), encoding="utf-8")
    if o.save:  # 只在第一次放进去，内存不足重开时接自己的自动存档
        (d / "save games").mkdir(exist_ok=True); shutil.copyfile(o.save, d / "save games/autosave.v3")
        (d / "continue_game.json").write_text(json.dumps({"title": "autosave", "desc": "", "date": time.strftime("%Y-%m-%d %H:%M:%S"), "rawGameVersion": json.loads((d / "continue_game.json").read_text(encoding="utf-8")).get("rawGameVersion", "")}), encoding="utf-8")
        o.arg, o.save = [x for x in o.arg if x != "-continuelastsave"] + ["-continuelastsave"], None
    cmd = [str(GAME / "binaries/victoria3.exe"), f"--userdir={d.as_posix()}", "-gdpr-compliant", "-debug_mode", f"-start_tag={o.tag}", "-no_crash_reporter", "-no_notifications", "-only_log_asserts"] + ([] if o.play else ["-handsoff", f"-run_until={o.until}"]) + o.arg
    p = subprocess.Popen(cmd, cwd=GAME / "binaries", creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    t, low, why, thin = time.time(), 10**9, "自行退出", 0
    left, start, stat = sorted(o.shots), None, d / "logs/custom_automated_stats.log"
    tail = Tail(d / "logs")
    print("pid", p.pid, flush=True)
    while p.poll() is None:
        time.sleep(3); tail.step(); aside(p.pid); f = free_mb(); low = min(low, f)
        if start is None and stat.exists() and "time-to-reach-ingame-idler" in stat.read_text(encoding="utf-8", errors="replace") or start is None and o.play and time.time() - t > 100: start = time.time(); print("已进入游戏", flush=True)
        if start and left and time.time() - start >= left[0]:
            n = left.pop(0); print("截图", n, shot(p.pid, d / f"shot_{n}.png"), flush=True)
            if o.play and not left: why = "截图完毕"; break
        thin = thin + 1 if f < max(o.min_free, 400) else 0
        if thin >= 10 or free_mb(True) < 4000: why = f"空闲内存只剩 {f} MB"; break
        if time.time() - t > o.minutes * 60: why = "到时"; break
    if p.poll() is None: p.kill(); p.wait()
    tail.step()
    print(f"结束：{why}，用时 {time.time() - t:.0f} 秒，退出码 {p.returncode}，空闲内存最低 {low} MB", flush=True)
    return why


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import ctypes
    ctypes.windll.user32.SetProcessDPIAware()
    main()
