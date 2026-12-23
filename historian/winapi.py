"""悬浮窗要用到的 Windows 接口：置顶、鼠标穿透、全局热键、截取游戏画面。"""
from __future__ import annotations

import ctypes
import os
import struct
import threading
import time
import zlib
from ctypes import wintypes as w

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

_P = ctypes.c_void_p
_WNDENUM = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
for lib, name, res, args in [
    (user32, "GetForegroundWindow", w.HWND, []), (user32, "SetForegroundWindow", w.BOOL, [w.HWND]),
    (user32, "GetWindowThreadProcessId", w.DWORD, [w.HWND, ctypes.POINTER(w.DWORD)]),
    (user32, "BringWindowToTop", w.BOOL, [w.HWND]), (user32, "AttachThreadInput", w.BOOL, [w.DWORD, w.DWORD, w.BOOL]),
    (kernel32, "GetCurrentThreadId", w.DWORD, []),
    (user32, "GetWindowLongPtrW", ctypes.c_ssize_t, [w.HWND, ctypes.c_int]),
    (user32, "SetWindowLongPtrW", ctypes.c_ssize_t, [w.HWND, ctypes.c_int, ctypes.c_ssize_t]),
    (user32, "SetWindowPos", w.BOOL, [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]),
    (user32, "GetWindowRect", w.BOOL, [w.HWND, ctypes.POINTER(w.RECT)]),
    (user32, "IsWindow", w.BOOL, [w.HWND]), (user32, "IsIconic", w.BOOL, [w.HWND]), (user32, "IsWindowVisible", w.BOOL, [w.HWND]),
    (user32, "EnumWindows", w.BOOL, [_WNDENUM, w.LPARAM]), (user32, "GetAncestor", w.HWND, [w.HWND, w.UINT]),
    (user32, "WindowFromPoint", w.HWND, [w.POINT]), (user32, "SetWindowDisplayAffinity", w.BOOL, [w.HWND, w.DWORD]),
    (user32, "GetDC", w.HDC, [w.HWND]), (user32, "ReleaseDC", ctypes.c_int, [w.HWND, w.HDC]),
    (user32, "RegisterHotKey", w.BOOL, [w.HWND, ctypes.c_int, w.UINT, w.UINT]),
    (user32, "UnregisterHotKey", w.BOOL, [w.HWND, ctypes.c_int]),
    (user32, "PeekMessageW", w.BOOL, [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]),
    (user32, "MessageBoxW", ctypes.c_int, [w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT]),
    (kernel32, "OpenProcess", w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]), (kernel32, "CloseHandle", w.BOOL, [w.HANDLE]),
    (kernel32, "QueryFullProcessImageNameW", w.BOOL, [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]),
    (kernel32, "CreateMutexW", w.HANDLE, [_P, w.BOOL, w.LPCWSTR]),
    (gdi32, "CreateCompatibleDC", w.HDC, [w.HDC]), (gdi32, "CreateCompatibleBitmap", w.HBITMAP, [w.HDC, ctypes.c_int, ctypes.c_int]),
    (gdi32, "SelectObject", w.HGDIOBJ, [w.HDC, w.HGDIOBJ]), (gdi32, "DeleteObject", w.BOOL, [w.HGDIOBJ]),
    (gdi32, "DeleteDC", w.BOOL, [w.HDC]), (gdi32, "SetStretchBltMode", ctypes.c_int, [w.HDC, ctypes.c_int]),
    (gdi32, "StretchBlt", w.BOOL, [w.HDC] + [ctypes.c_int] * 4 + [w.HDC] + [ctypes.c_int] * 4 + [w.DWORD]),
    (gdi32, "GetDIBits", ctypes.c_int, [w.HDC, w.HBITMAP, w.UINT, w.UINT, _P, _P, w.UINT]),
]:
    f = getattr(lib, name)
    f.restype, f.argtypes = res, args

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_LAYERED, WS_EX_NOACTIVATE = 0x20, 0x80, 0x80000, 0x08000000
GAME_EXE = "victoria3.exe"


def dpi_aware():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except OSError:
        user32.SetProcessDPIAware()


def scale_factor() -> float:
    try:
        return user32.GetDpiForSystem() / 96
    except AttributeError:
        return 1.0


def single_instance(name="Vic3Historian") -> bool:
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183


def message_box(text: str, title="史官"):
    user32.MessageBoxW(None, text, title, 0x40)


def pid_of(hwnd) -> int:
    p = w.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
    return p.value


def exe_of(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        return os.path.basename(buf.value).lower() if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def rect_of(hwnd) -> tuple | None:
    r = w.RECT()
    return (r.left, r.top, r.right, r.bottom) if user32.GetWindowRect(hwnd, ctypes.byref(r)) else None


def find_window(exe=GAME_EXE):
    """返回该程序最大的可见窗口。"""
    best, cache = [0, None], {}

    def cb(h, _):
        if user32.IsWindowVisible(h):
            pid = pid_of(h)
            if pid not in cache:
                cache[pid] = exe_of(pid)
            if cache[pid] == exe:
                r = rect_of(h)
                area = (r[2] - r[0]) * (r[3] - r[1]) if r else 0
                if area > best[0]:
                    best[:] = [area, h]
        return True
    user32.EnumWindows(_WNDENUM(cb), 0)
    return best[1]


def foreground():
    return user32.GetForegroundWindow()


def activate(hwnd) -> bool:
    """把键盘焦点交给某个窗口。系统会拦截后台程序抢焦点，此时临时并入前台窗口的输入队列再试。"""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() == hwnd:
        return True
    me = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    if other and other != me and user32.AttachThreadInput(me, other, True):
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            user32.AttachThreadInput(me, other, False)
    return user32.GetForegroundWindow() == hwnd


def style_overlay(hwnd, click_through=False):
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE
    ex = ex | WS_EX_TRANSPARENT if click_through else ex & ~WS_EX_TRANSPARENT
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
    try:  # Windows 11 圆角
        v = ctypes.c_int(2)
        ctypes.WinDLL("dwmapi").DwmSetWindowAttribute(w.HWND(hwnd), 33, ctypes.byref(v), 4)
    except OSError:
        pass


def keep_on_top(hwnd):
    user32.SetWindowPos(hwnd, w.HWND(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # 不移动、不改大小、不激活


VK = {**{f"F{i}": 0x6F + i for i in range(1, 25)}, "PAUSE": 0x13, "INSERT": 0x2D, "HOME": 0x24, "END": 0x23}


class Hotkey(threading.Thread):
    """全局热键。只在 enabled 为真时占用按键，切到别的程序时自动让出。"""

    def __init__(self, key: str, callback):
        super().__init__(daemon=True)
        self.vk = VK.get(key.upper(), VK["F9"])
        self.callback, self.enabled, self.ok = callback, False, None

    def run(self):
        held, msg = False, w.MSG()
        while True:
            if self.enabled and not held:
                held = bool(user32.RegisterHotKey(None, 1, 0x4000, self.vk))
                self.ok = held
            elif not self.enabled and held:
                user32.UnregisterHotKey(None, 1)
                held = False
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                if msg.message == 0x0312:
                    self.callback()
            time.sleep(0.05 if held else 0.2)


def png(width: int, height: int, rgb: bytes) -> bytes:
    raw = b"".join(b"\0" + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def grab(rect, max_width=1440) -> bytes:
    """截取屏幕区域，返回 PNG。"""
    x0, y0, x1, y1 = rect
    sw, sh = x1 - x0, y1 - y0
    k = min(1.0, max_width / sw)
    dw, dh = int(sw * k), int(sh * k)
    screen = user32.GetDC(None)
    dc = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, dw, dh)
    old = gdi32.SelectObject(dc, bmp)
    try:
        gdi32.SetStretchBltMode(dc, 4)
        if not gdi32.StretchBlt(dc, 0, 0, dw, dh, screen, x0, y0, sw, sh, 0x00CC0020):
            raise OSError("截图失败")
        gdi32.SelectObject(dc, old)
        hdr = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, dw, -dh, 1, 32, 0, 0, 0, 0, 0, 0), 64)
        buf = ctypes.create_string_buffer(dw * dh * 4)
        if not gdi32.GetDIBits(dc, bmp, 0, dh, buf, hdr, 0):
            raise OSError("读取截图失败")
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(dc)
        user32.ReleaseDC(None, screen)
    b = buf.raw.translate(bytes(i & 0xFC for i in range(256)))  # 去掉肉眼难辨的低位，压缩后小得多
    rgb = bytearray(dw * dh * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = b[2::4], b[1::4], b[0::4]
    return png(dw, dh, bytes(rgb))


def covered(hwnd, rect, allow_pid: int) -> bool:
    """游戏窗口的几个取样点是否被别的程序挡住（避免把无关窗口截进去）。"""
    x0, y0, x1, y1 = rect
    hits = 0
    for fx in (0.05, 0.35, 0.65, 0.95):
        for fy in (0.05, 0.35, 0.65, 0.95):
            h = user32.WindowFromPoint(w.POINT(int(x0 + (x1 - x0) * fx), int(y0 + (y1 - y0) * fy)))
            root = user32.GetAncestor(h, 2) if h else None
            if root != hwnd and pid_of(root or 0) != allow_pid:
                hits += 1
    return hits > 2  # 容许桌面小挂件，但不容许整个窗口压在上面


def grab_game(hwnd, own_hwnd) -> bytes | None:
    """截取游戏画面；截的瞬间让悬浮窗对截图不可见。"""
    rect = rect_of(hwnd)
    if not rect or user32.IsIconic(hwnd) or covered(hwnd, rect, os.getpid()):
        return None
    user32.SetWindowDisplayAffinity(own_hwnd, 0x11)
    try:
        time.sleep(0.12)
        return grab(rect)
    finally:
        user32.SetWindowDisplayAffinity(own_hwnd, 0)
