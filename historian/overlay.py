"""浮在游戏右上角的史官窗口。界面线程只画图；解析与 AI 都在后台，用队列传回结果。"""
from __future__ import annotations

import os
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

from . import brain as brain_mod
from . import aftermath, autostart, digest, economy, melt, paths, report, setup_game, store, strife, wealth, winapi
from . import nation as nation_mod
from . import oath as oath_mod
from . import orders as orders_mod
from .gamedata import GameData
from .ideology import AXES, AXIS_NAME, describe
from .snapshot import date_key
from .watcher import Watcher

PALETTE = {  # 奏折两色：昼为宣纸，夜为灯下。朱色只留给御批、界栏与印
    "day": dict(paper="#f4ead3", ink="#2a2219", red="#b23527", edge="#c9b48a", dim="#85745a", line="#dcaa97", slip="#eadbb8", gold="#8a5a12", green="#4e6b4a"),
    "night": dict(paper="#3a3024", ink="#e6d6b4", red="#e2705c", edge="#5d4c36", dim="#a8956f", line="#6b4437", slip="#4a3d2d", gold="#d9b26a", green="#9db68f"),
}
COVER, COVER_EDGE, COVER_SLIP = "#d9a52e", "#a87a18", "#f8efd9"


class C:
    """当前配色。"""
    paper = ink = red = edge = dim = line = slip = gold = green = ""

    @classmethod
    def use(cls, name):
        for k, v in PALETTE.get(name, PALETTE["day"]).items():
            setattr(cls, k, v)


DEFAULT_OFFSET = (312, 120)  # 右侧大纲栏的左边、日期栏的下边，不挡游戏常用区
DEFAULT_SIZE = [372, 600]
TABS = ["起居", "国势", "财富", "纪事", "主义", "利维坦", "誓言"]
REF = re.compile(r"\[#(\d+)\]")
YES = re.compile(r"(?:准|准奏|照准|依议|可|可以|办|照办|就这么办|同意|是|行|好)[了吧的]?[。！!]*")
NO = re.compile(r"(?:不准|不可|不行|驳回|留中|算了|作罢|罢了|不办|不|否|别)[了吧]?[。！!]*")
PIECE = re.compile(r"(\d[\d.,]*%?)( ?(?:亿镑|万镑|镑|人|级|倍))?([，。；：、）]*)|(.)([，。；：、）]*)")  # 不可拆开的最小一截


def wrap(text: str, width: float, measure) -> list[list[tuple[str, bool]]]:
    """自行折行：日期、数目连同单位和其后的标点不拆开。measure(文字, 是否数目) 给出宽度；每行为 [(文字, 是否数目)]。"""
    lines, room = [[]], width
    for num, unit, tail, ch, stop in PIECE.findall(text):
        bits = [(num, True), (unit + tail, False)] if num else [(ch + stop, False)]
        need = sum(measure(t, n) for t, n in bits if t)
        if need > room and lines[-1]:
            lines.append([])
            room = width
            if ch == " ":
                continue
        lines[-1] += [b for b in bits if b[0]]
        room -= need
    return lines


class Overlay:
    def __init__(self, gd: GameData, watcher_folder=None, brain=None, with_game=False):
        winapi.dpi_aware()
        self.gd, self.cfg = gd, paths.load_config()
        C.use(self.cfg.get("theme", "day"))
        self.brain = brain or brain_mod.Brain(gd)
        self.game: store.Game | None = store.current()
        self.q: queue.Queue = queue.Queue()
        self.jobs: queue.Queue = queue.Queue()
        self.k = winapi.scale_factor()
        self.root = r = tk.Tk()
        r.title("史官")
        r.withdraw()
        r.overrideredirect(True)
        r.configure(bg=C.edge)
        r.attributes("-topmost", True)
        r.attributes("-alpha", self._alpha())
        fams = set(tkfont.families(r))
        serif = next((f for f in ("华文中宋", "STZhongsong", "STSong", "华文宋体", "宋体", "SimSun") if f in fams), "Microsoft YaHei UI")
        px = self.px
        kai = next((f for f in ("楷体", "KaiTi", "STKaiti", "华文楷体") if f in fams), serif)
        self.f_body = tkfont.Font(r, family=kai, size=-px(16))
        self.f_pen = tkfont.Font(r, family=kai, size=-px(19))
        self.f_small = tkfont.Font(r, family=serif, size=-px(12))
        self.f_num = tkfont.Font(r, family=serif, size=-px(15))  # 楷体的数字像等宽字，正文里的数目改用宋体
        self.f_bold = tkfont.Font(r, family=serif, size=-px(13), weight="bold")
        self.f_title = tkfont.Font(r, family=serif, size=-px(17), weight="bold")
        self.f_big = tkfont.Font(r, family=serif, size=-px(23), weight="bold")

        self.size = list(self.cfg.get("size") or DEFAULT_SIZE)
        self.offset = list(self.cfg.get("offset") or DEFAULT_OFFSET)  # 距游戏窗口右边、上边
        self.collapsed = self.through = self.visible = False
        self.tab, self.axis = "起居", None
        self.busy = 0
        self.unread = False
        self.shot: bytes | None = None
        self.pending: list[dict] = []
        self.last_remark = 0.0
        self.rest_until = 0.0
        self.question = ""
        self.stream_open = False
        self.draft: dict | None = None
        self.confirm: str | None = None
        self.show_all = False
        self.item, self.half = None, False  # 国势页：展开的条目、增长率按年或半年
        self.purse = "top1"  # 财富页：走势看哪一项
        self.opts: list[str] = []
        self.opts_head, self.opts_cmds = "", None
        self.awaiting: list[dict] = []  # 秘书拟好、等君上点“准”的大事
        self.slips: list[dict] = []  # 已指给玩家、等他在游戏里点的手令（台账里的行）
        self.hb: dict = {}  # 最近一份存档里户部的数目
        self.ledger: orders_mod.Ledger | None = None
        self.game_hwnd, self.game_seen = None, 0.0
        self.with_game, self.gone_at = with_game, None  # 随游戏打开的，也随游戏关闭
        self.parse_note = ""

        self._build()
        r.update_idletasks()
        self.hwnd = int(r.wm_frame(), 16)
        winapi.style_overlay(self.hwnd)
        self.hotkey = winapi.Hotkey(self.cfg["hotkey"], lambda: self.post(self.on_hotkey))
        self.hotkey.start()
        threading.Thread(target=self._worker, daemon=True).start()
        self._take_game((self.game.snapshot() if self.game else None) or {})
        self.watcher = Watcher(lambda k, p: self.post(lambda: self.on_watch(k, p)), watcher_folder)
        self._load_history()
        self.refresh()
        self.watcher.start()
        self._pump()
        self._follow()

    def px(self, n) -> int:
        return max(1, round(n * self.k))

    def _alpha(self) -> float:
        return min(self.cfg["opacity"], 0.996)  # 设成 1.0 时 Tk 会撤掉分层属性，窗口反而整个消失

    def run(self):
        self.root.mainloop()

    def post(self, fn):
        self.q.put(fn)

    # ---------- 布局 ----------
    def _label(self, parent, text="", font=None, fg=None, **kw):
        return tk.Label(parent, text=text, font=font or self.f_body, fg=fg or C.ink, bg=kw.pop("bg", parent["bg"]), bd=0, **kw)

    def _button(self, parent, text, cmd, fg=None, bg=None, font=None, padx=8, pady=3):
        fg, bg = fg or C.gold, bg or C.slip
        b = self._label(parent, text, font or self.f_small, fg, bg=bg, padx=self.px(padx), pady=self.px(pady), cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg=C.edge))
        b.bind("<Leave>", lambda e: b.configure(bg=bg))
        return b

    def _build(self):
        px, r = self.px, self.root
        self._build_cover()
        self.box = tk.Frame(r, bg=C.paper)
        self.box.pack(fill="both", expand=True, padx=1, pady=1)
        frame = tk.Frame(self.box, bg=C.red)  # 朱色版框
        frame.pack(fill="both", expand=True, padx=px(6), pady=px(6))
        self.main = tk.Frame(frame, bg=C.paper)
        self.main.pack(fill="both", expand=True, padx=1, pady=1)

        # 右缘：竖题与竖排页签，如折本书口
        side = tk.Frame(self.main, bg=C.paper, width=px(36))
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        tk.Frame(self.main, bg=C.red, width=1).pack(side="right", fill="y")
        self.title = self._label(side, "起居注", self.f_title, pady=px(8), cursor="fleur")
        self.title.pack(fill="x")
        tk.Frame(side, bg=C.line, height=1).pack(fill="x")
        self.tabs = {}
        for name in TABS:
            b = self._label(side, "\n".join(name), self.f_small, C.dim, pady=px(5), cursor="hand2")
            b.bind("<Button-1>", lambda e, n=name: self.show(n))
            b.pack(fill="x")
            tk.Frame(side, bg=C.line, height=1).pack(fill="x")
            self.tabs[name] = b

        left = tk.Frame(self.main, bg=C.paper)
        left.pack(side="left", fill="both", expand=True)
        h = self.head = tk.Frame(left, bg=C.paper, cursor="fleur")
        h.pack(fill="x", padx=(px(10), px(4)), pady=(px(6), px(4)))
        self.dot = tk.Canvas(h, width=px(10), height=px(10), bg=C.paper, highlightthickness=0)
        self.dot.pack(side="left", padx=(0, px(6)))
        self.sub = self._label(h, "", self.f_bold)
        self.sub.pack(side="left")
        self._button(h, "⋯", self.menu, C.dim, C.paper, self.f_bold, 6, 1).pack(side="right")
        self._button(h, "合折", self.toggle, C.dim, C.paper, None, 5, 1).pack(side="right")
        self._button(h, "掌灯" if self.cfg.get("theme", "day") == "day" else "熄灯", self.flip_theme, C.dim, C.paper, None, 5, 1).pack(side="right")
        for x in (h, self.title, self.sub, self.dot):
            x.bind("<Button-1>", self._drag_start)
            x.bind("<B1-Motion>", self._drag)
            x.bind("<ButtonRelease-1>", self._drag_end)
            x.bind("<Double-Button-1>", lambda e: self.toggle())
        tk.Frame(left, bg=C.red, height=1).pack(fill="x")

        # 底部输入栏先占位，中间区域再填满
        self.foot = self._label(left, "", self.f_small, C.dim, anchor="w", justify="left", padx=px(10), pady=px(4))
        self.foot.pack(side="bottom", fill="x")
        bar = tk.Frame(left, bg=C.slip)
        bar.pack(side="bottom", fill="x", padx=px(8), pady=(px(6), 0))
        self.cam = self._button(bar, "附图", self.take_shot, C.dim)
        self.cam.pack(side="left")
        self.entry = tk.Entry(bar, bg=C.slip, fg=C.red, insertbackground=C.red, relief="flat", font=self.f_body, bd=0, width=1)
        self.entry.pack(side="left", fill="x", expand=True, ipady=px(6), padx=px(4))
        self._button(bar, "批下", self.send, C.red).pack(side="right")
        self.entry.bind("<Button-1>", lambda e: self.focus_entry())
        self.entry.bind("<Return>", lambda e: self.send())
        self.entry.bind("<Escape>", lambda e: self.give_back())
        self.hint = self._label(self.entry, "朱笔在此", self.f_body, C.dim, bg=C.slip, cursor="xterm")
        self.hint.place(x=0, rely=0.5, anchor="w")
        self.hint.bind("<Button-1>", lambda e: self.focus_entry())
        self.entry.bind("<FocusIn>", lambda e: self.hint.place_forget())
        self.entry.bind("<FocusOut>", lambda e: self.entry.get() or self.hint.place(x=0, rely=0.5, anchor="w"))
        self.options = tk.Frame(left, bg=C.paper)
        self.options.pack(side="bottom", fill="x", padx=px(8))

        mid = self.mid = tk.Frame(left, bg=C.paper)
        mid.pack(fill="both", expand=True)
        self.texts = {}
        for name in TABS:
            x = tk.Text(mid, bg=C.paper, fg=C.ink, font=self.f_body, wrap="char", bd=0, highlightthickness=0, cursor="arrow",
                        padx=px(12), pady=px(6), spacing1=px(3), spacing2=px(5), spacing3=px(4), takefocus=0, state="disabled",
                        width=1, height=1, selectbackground=C.edge, selectforeground=C.ink)
            for tag, kw in {
                "dim": dict(foreground=C.dim, font=self.f_small), "brass": dict(foreground=C.gold), "seal": dict(foreground=C.red),
                "jade": dict(foreground=C.green), "bold": dict(font=self.f_bold), "big": dict(font=self.f_big, spacing3=px(4)),
                "title": dict(font=self.f_title, spacing1=px(12)), "me": dict(foreground=C.red, font=self.f_pen, lmargin1=px(20), lmargin2=px(20)),
                "who": dict(foreground=C.dim, font=self.f_small, spacing1=px(9)),
                "num": dict(font=self.f_num),
                "ref": dict(foreground=C.gold, font=self.f_small),
            }.items():
                x.tag_configure(tag, **kw)
            self.texts[name] = x
        self.chat = self.texts["起居"]
        for name in ("起居", "纪事"):
            self._rule(self.texts[name])

        grip = tk.Frame(self.box, bg=C.red, width=px(12), height=px(3), cursor="size_ne_sw")
        grip.place(relx=0, rely=1.0, anchor="sw")
        grip.bind("<B1-Motion>", self._resize)
        grip.bind("<ButtonRelease-1>", self._resize_end)
        self.show(self.tab)

    def _rule(self, x):
        """朱丝栏：在每一行字的下方画一条贯通的细线，随文字滚动。"""
        lines, st = [], {"job": None}

        def draw():
            st["job"] = None
            if not x.winfo_exists() or not x.winfo_ismapped():
                return
            h, ys, y = x.winfo_height(), [], self.px(6)
            while y < h:
                d = x.dlineinfo(f"@0,{y}")
                if not d or ys and d[1] + d[3] <= ys[-1] + 1:  # 已到末行
                    break
                ys.append(d[1] + d[3] - 1)
                y = d[1] + d[3] + 1
            pitch = self.px(22)
            y = (ys[-1] if ys else 0) + pitch
            while y < h:  # 空白处照样有栏
                ys.append(y)
                y += pitch
            while len(lines) < len(ys):
                lines.append(tk.Frame(x, bg=C.line, height=1))
            for i, f in enumerate(lines):
                if i < len(ys):
                    f.place(x=0, y=ys[i] - self.px(6), relwidth=1, height=1)
                else:
                    f.place_forget()

        def later(*_):
            if not st["job"]:
                st["job"] = x.after(15, draw)
        x.configure(yscrollcommand=later)
        x.bind("<Configure>", later)
        x.bind("<Map>", later)

    # 合上的折子：明黄封面，有新话时贴“有本奏”
    def _build_cover(self):
        px = self.px
        c = self.cover = tk.Canvas(self.root, width=px(56), height=px(196), bg=COVER, highlightthickness=0, cursor="hand2")
        c.bind("<Button-1>", self._drag_start)
        c.bind("<B1-Motion>", self._drag)

        def up(e):
            if abs(e.x_root - self._d[0]) + abs(e.y_root - self._d[1]) < 5:
                self.toggle()
            else:
                self._drag_end(e)
        c.bind("<ButtonRelease-1>", up)

    def _draw_cover(self):
        c, px = self.cover, self.px
        c.delete("all")
        w, h = px(56), px(196)
        c.create_rectangle(px(2), px(2), w - px(3), h - px(3), outline=COVER_EDGE, width=px(1))
        t = self._book()
        c.create_rectangle(px(16), px(12), px(40), px(22) + px(19) * len(t), fill=COVER_SLIP, outline="#b23527")
        c.create_text(px(28), px(17), text="\n".join(t), font=self.f_title, fill="#2a2219", anchor="n", justify="center")
        msg = "有本奏" if self.unread else "落笔中" if self.busy else ""
        n = self.game.timeline[-1].get("nation") if self.game and self.game.timeline else None
        c.create_text(w / 2, h - px(10), text="\n".join(msg) if msg else (n or {}).get("grade", ""), font=self.f_bold,
                      fill="#a3200f" if self.unread else "#5c420c", anchor="s", justify="center")

    def _book(self) -> str:
        name = self.game.snapshot()["player"]["name"] if self.game and self.game.timeline else ""
        return name + "起居注" if 0 < len(name) <= 3 else "起居注"

    def flip_theme(self):
        name = "night" if self.cfg.get("theme", "day") == "day" else "day"
        self.set_cfg(theme=name)
        C.use(name)
        text, keep, opts = self.entry.get(), self.chat.get("stream", "end-1c") if self.stream_open else None, (self.opts, self.opts_head, self.opts_cmds)
        self.stream_open = False
        self.root.configure(bg=C.edge)
        self.box.destroy()
        self.cover.destroy()
        self._build()
        self._load_history()
        self.entry.insert(0, text)
        if text:
            self.hint.place_forget()
        self._set_shot(self.shot)
        self.set_options(*opts)
        if keep:
            self._stream(keep.split("\n", 1)[-1].rstrip("\n"))
        self.refresh()

    @property
    def cw(self) -> int:
        """正文可用宽度（未缩放）。"""
        return self.size[0] - 80

    def anchor(self):
        """悬浮窗依附的矩形：有游戏用游戏窗口，否则用主屏幕。"""
        r = winapi.rect_of(self.game_hwnd) if self.game_hwnd else None
        if r and r[2] - r[0] > 400 and r[0] > -10000:
            return r
        return (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())

    def place(self):
        x0, y0, x1, y1 = self.anchor()
        w = self.px(56 if self.collapsed else self.size[0])
        h = self.px(196) if self.collapsed else min(self.px(self.size[1]), y1 - y0 - self.px(20))
        x = max(x0, min(x1 - w, x1 - w - self.px(self.offset[0])))
        y = max(y0, min(y1 - h, y0 + self.px(self.offset[1])))
        geo = f"{w}x{h}+{x}+{y}"
        if geo != getattr(self, "_geo", None):
            self._geo = geo
            self.root.geometry(geo)

    def _drag_start(self, e):
        self._d = (e.x_root, e.y_root, *self.offset)

    def _drag(self, e):
        x, y, ox, oy = self._d
        x0, y0, x1, y1 = self.anchor()
        self.offset = [max(0, min((x1 - x0) / self.k - self.size[0], ox - (e.x_root - x) / self.k)),
                       max(0, min((y1 - y0) / self.k - 40, oy + (e.y_root - y) / self.k))]
        self.place()

    def _drag_end(self, e):
        paths.save_config({"offset": [round(v) for v in self.offset]})

    def _resize(self, e):
        x0, y0, x1, y1 = self.anchor()
        right = x1 - self.px(self.offset[0])
        self.size = [round(max(300, min(720, (right - e.x_root) / self.k))),
                     round(max(460, min((y1 - y0) / self.k - 20, (e.y_root - self.root.winfo_y()) / self.k)))]
        self.place()

    def _resize_end(self, e):
        paths.save_config({"size": self.size})
        self.set_options(self.opts, self.opts_head, self.opts_cmds)
        self.refresh()

    # ---------- 与游戏的关系 ----------
    def _follow(self):
        now = time.time()
        if self.game_hwnd and not winapi.user32.IsWindow(self.game_hwnd):
            self.game_hwnd, self.gone_at = None, now
            self._foot()
        if not self.game_hwnd and now - self.game_seen > 2:
            self.game_seen = now
            self.game_hwnd = winapi.find_window()
            if self.game_hwnd:
                self._foot()
        if self.game_hwnd:
            self.gone_at = None
        elif self.with_game and self.gone_at and now - self.gone_at > 10 and not self.busy:  # 留十秒，以防只是切换显示模式
            return self.root.destroy()
        fg = winapi.foreground()
        mine = bool(fg) and winapi.pid_of(fg) == os.getpid()
        vis = not self.game_hwnd or fg == self.game_hwnd or mine or not self.cfg.get("follow_game", True)
        if vis != self.visible:
            self.visible = vis
            if vis:
                self._geo = None
                self.place()
                self.root.deiconify()
                winapi.style_overlay(self.hwnd, self.through)
            else:
                self.root.withdraw()
        if vis:
            self.place()
            winapi.keep_on_top(self.hwnd)
        self.hotkey.enabled = vis
        self.root.after(350, self._follow)

    def focus_entry(self):
        winapi.activate(self.hwnd)
        self.entry.focus_force()

    def give_back(self):
        """把键盘还给游戏。"""
        self.root.focus_set()
        if self.game_hwnd:
            winapi.activate(self.game_hwnd)

    def on_hotkey(self):
        if self.through:
            self.set_through(False)
        elif self.collapsed:
            self.toggle()
            self.show("起居")
            self.focus_entry()
        elif winapi.pid_of(winapi.foreground() or 0) == os.getpid():
            self.toggle()
            self.give_back()
        else:
            self.show("起居")
            self.focus_entry()

    def toggle(self):
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.box.pack_forget()
            self.cover.pack(fill="both", expand=True)
        else:
            self.cover.pack_forget()
            self.box.pack(fill="both", expand=True, padx=1, pady=1)
            self.unread = False
        self.root.update_idletasks()
        self._geo = None
        self.place()
        self._header()

    def set_through(self, on: bool):
        self.through = on
        winapi.style_overlay(self.hwnd, on)
        self.root.attributes("-alpha", 0.6 if on else self._alpha())
        self._foot()

    # ---------- 菜单 ----------
    def menu(self):
        def new(parent):
            return tk.Menu(parent, tearoff=0, font=self.f_small, bg=C.slip, fg=C.ink, activebackground=C.edge,
                           activeforeground=C.gold, bd=0, activeborderwidth=self.px(3))
        mark = lambda on: "● " if on else "　 "  # noqa: E731
        m = new(self.root)
        pm = new(m)
        for k, v in brain_mod.personas().items():
            pm.add_command(label=mark(k == self.cfg["persona"]) + v["name"], command=lambda k=k: self.set_cfg(persona=k))
        m.add_cascade(label="执笔之人", menu=pm)
        on = self.cfg["auto_remarks"]
        m.add_command(label=f"主动点评：{'开' if on else '关'}", command=lambda: self.set_cfg(auto_remarks=not on))
        m.add_command(label=f"鼠标穿透（{self.cfg['hotkey']} 解除）", command=lambda: self.set_through(True))
        om = new(m)
        for p in (100, 98, 90, 80, 65):
            om.add_command(label=mark(round(self.cfg["opacity"] * 100) == p) + f"{p}%",
                           command=lambda p=p: (self.set_cfg(opacity=p / 100), self.root.attributes("-alpha", self._alpha())))
        m.add_cascade(label="不透明度", menu=om)
        auto = autostart.enabled()
        m.add_command(label=f"随游戏启动：{'开' if auto else '关'}", command=lambda: self.set_autostart(not auto))
        m.add_command(label="直接传令：开（改回自己点）" if self.cfg.get("direct_orders") else "试一试直接传令", command=self.try_direct)
        m.add_command(label="位置复位", command=self.reset_place)
        m.add_separator()
        m.add_command(label="修史（写一章编年史）", command=lambda: self.write("chapter"))
        m.add_command(label="盖棺定论", command=lambda: self.write("epilogue"))
        m.add_command(label="导出史书（网页）", command=self.export)
        m.add_separator()
        m.add_command(label="退出史官", command=self.root.destroy)
        was_game = winapi.foreground() == self.game_hwnd
        winapi.activate(self.hwnd)  # 不在前台时，点菜单外面关不掉菜单
        try:
            m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            m.grab_release()
            if was_game and self.game_hwnd:
                winapi.activate(self.game_hwnd)

    def set_cfg(self, **kw):
        self.cfg.update(kw)
        paths.save_config(kw)
        self._foot()

    def set_autostart(self, on: bool):
        def done(r, err):
            self.say("史馆", f"未能设置随游戏启动：{err}" if err else "今后游戏一开，史官便到；游戏一关，史官自退。" if on else "今后不再随游戏启动。")
        self.job(autostart.enable if on else autostart.disable, done)

    def reset_place(self):
        self.offset, self.size = list(DEFAULT_OFFSET), list(DEFAULT_SIZE)
        paths.save_config({"offset": self.offset, "size": self.size})
        self.place()

    def export(self):
        if not self.game:
            return self.say("史馆", "尚无史料可导出。")
        p = report.write(self.game, self.gd)
        self.say("史馆", f"史书已成：{p}")
        os.startfile(p)

    # ---------- 后台 ----------
    def _pump(self):
        try:
            while True:
                fn = self.q.get_nowait()
                try:
                    fn()
                except Exception as e:
                    _log(e)
        except queue.Empty:
            pass
        self.root.after(50, self._pump)

    def _worker(self):
        while True:
            fn, done = self.jobs.get()
            try:
                res, err = fn(), None
            except Exception as e:
                res, err = None, e
                if not isinstance(e, brain_mod.BrainError):
                    _log(e)
            self.post(lambda: self._done(done, res, err))

    def job(self, fn, done):
        self.busy += 1
        self._header()
        self._foot()
        self.jobs.put((fn, done))

    def _done(self, done, res, err):
        self.busy -= 1
        if isinstance(err, brain_mod.QuotaError):
            self.rest_until = time.time() + 1800
        try:
            done(res, err)
        finally:
            self._header()
            self._foot()

    def on_watch(self, kind, p):
        if kind == "parsing":
            self.parse_note = "正在读新存档…"
        elif kind == "problem":
            self.parse_note = ""
            self.say("史馆", p)
        elif kind == "snapshot":
            self.parse_note = ""
            self.on_snapshot(p)
        self._foot()

    def on_snapshot(self, s):
        g = store.Game(s["playthrough"])
        changed = not self.game or self.game.id != g.id
        self.game = g
        res = g.ingest(s, self.gd)
        if changed:
            self.pending, self.awaiting, self.slips = [], [], []
            self._load_history()
        st = res["status"]
        self._take_game(s, changed)
        if st == "rewind":
            self.awaiting, self.slips = [], []
            self.ledger.void()
        else:
            self._reports()
        if st == "same":
            if res["events"]:
                self.record("史馆", f"补录内战 {len(res['events'])} 事，见“纪事”。")
                self.pending += res["events"]
                self.maybe_remark()
            self.refresh()
            return
        self.set_options([])
        self._show_awaiting()
        sc = g.timeline[-1]["score"]
        if st == "first":
            self.record("史馆", f"开卷：{s['player']['name']}，{s['date']}。据旧档追记往事 {len(res['events'])} 桩。时下判为“{sc['label']}”。" + self._nation_line())
        elif st == "rewind":
            self._load_history()
            self.pending = []
        else:
            old = g.timeline[-2]["score"]["label"]
            big = [e for e in res["events"] if e["level"] >= 2]
            if big or old != sc["label"]:  # 无要事便不打扰
                self.record("史馆", f"新录 {len(res['events'])} 事" + (f"，其中要事 {len(big)} 桩" if big else "") + "。"
                        + (f"主义由“{old}”转为“{sc['label']}”。" if old != sc["label"] else "")
                        + self._nation_line())
            self.pending += res["events"]
        self.refresh()
        self.maybe_remark()

    def _nation_line(self) -> str:
        t = self.game.timeline
        n, old = t[-1].get("nation"), t[-2].get("nation") if len(t) > 1 else None
        if not n:
            return ""
        return f"国势 {n['total']:.0f} 分（{n['grade']}" + (f"，{n['total'] - old['total']:+.1f}" if old else "") + "）。"

    def maybe_remark(self):
        """只在值得说话时开口：有大事，或要事积到三件；两次点评之间留出间隔；每日有上限。"""
        if not self.cfg["auto_remarks"] or not self.pending or self.busy:
            return
        big = sum(e["level"] == 3 for e in self.pending)
        mid = sum(e["level"] == 2 for e in self.pending)
        if not big and mid < 3:
            return
        now = time.time()
        wait = max(self.last_remark + 60 * self.cfg["min_minutes_between_remarks"], self.rest_until) - now
        if wait > 0:
            if not getattr(self, "_later", None):
                def again():
                    self._later = None
                    self.maybe_remark()
                self._later = self.root.after(int(wait * 1000) + 500, again)
            return
        if brain_mod.calls_today() >= self.cfg["daily_call_limit"]:
            return
        evs = sorted(self.pending, key=lambda e: (-e["level"], date_key(e["date"])))[:25]
        self.pending, self.last_remark, g = [], now, self.game

        def done(r, err):
            if self.game is not g:
                return
            if err:
                if isinstance(err, brain_mod.QuotaError):
                    self.pending = evs + self.pending
                self.say("史馆", str(err))
                return
            text = r["remark"] + (("\n" + r["question"]) if r["question"] else "")
            self.question = r["question"]
            self.record("史官", text, g=g)
            if not (self.awaiting or self.slips):  # 大事候批时，票拟不去挤它
                self.set_options(r["options"])
            self.ping()
        self.job(lambda: self.brain.remark(g, evs), done)

    # ---------- 对话 ----------
    def send(self, text=None):
        text = (text or self.entry.get()).strip()
        if not text:
            return
        if not self.game:
            self.say("史馆", "尚未读到存档。请在游戏里存一次档，史官便会开卷。")
            return
        self.entry.delete(0, "end")
        self.set_options([])
        self.show("起居")
        g, shot = self.game, self.shot
        self.record("君上", text + ("（附截图）" if shot else ""), g=g)
        asked, self.question = self.question, ""
        if self.awaiting and (YES.fullmatch(text) or NO.fullmatch(text)):
            self.give_back()
            return self.rule(bool(YES.fullmatch(text)))
        called = bool(brain_mod.CALLED.match(text))
        if not shot and (called or self.hb and brain_mod.looks_like_order(text)):
            self.give_back()
            if not self.hb:
                return self.record("秘书", "此局不见户部。或是“户部”模组未装、未启用，或是开局未满一月。臣无处传令，请君上在启动器里查一查。", g=g)
            return self.instruct(g, text, asked)
        self._ask(g, text, asked, shot)

    # ---------- 秘书 ----------
    def _take_game(self, s, fresh=True):
        self.hb = (s.get("wealth") or {}).get("hb") or {}
        if self.game and (fresh or not self.ledger):
            self.ledger = orders_mod.Ledger(self.game.dir)

    def instruct(self, g, text, asked=""):
        """把一句吩咐交秘书译成手令；若其实是在问话，转给史官。"""
        hb, wait = dict(self.hb), list(self.awaiting)

        def done(p, err):
            if self.game is not g:  # 其间换了局，旧令不可下到新局
                return
            if err:
                self.say("史馆", str(err))
                return self._show_awaiting()
            if p["kind"] == "question":
                self._ask(g, text, asked, None)
                return self._show_awaiting()
            if p["kind"] != "order":
                ask = "臣未解圣意，请说得再明白些。" if p["kind"] == "unclear" else "此事户部没有办法可用，须君上亲自去办。"
                self.record("秘书", p["reply"] or p["why"] or ask, g=g)
                self.ping()
                return self._show_awaiting()
            self.propose(p, g)
        self.job(lambda: self.brain.plan(g, text, hb, wait), done)

    def propose(self, p, g):
        ds = p["orders"]
        big = [d for d in ds if orders_mod.ORDERS[d["cmd"]].big]
        small = [d for d in ds if d not in big]
        text = "臣拟：" + ("" if len(ds) == 1 else "\n") + "\n".join(("" if len(ds) == 1 else orders_mod.cn(i) + "、") + orders_mod.say(d, self.hb) + "。" for i, d in enumerate(ds, 1))
        text += "".join("\n" + p[k] for k in ("why", "reply") if p[k])
        if p["bad"]:
            text += "\n另有不合规矩的，臣已弃去。"
        if big:
            text += "\n" + "、".join(f"“{orders_mod.say(d)}”" for d in big) + "事关重大，候君上亲批。"
        self.record("秘书", text, g=g)
        self.awaiting = big
        self._show_awaiting()
        if small:
            self.dispatch(small, g)
        self.ping()

    def _show_awaiting(self):
        """底部常备的几句：大事候批在先，其次是还没抄的手令。"""
        if self.awaiting:
            self.set_options(["准", "不准"], "大事，圈选即批")
        elif self.slips:
            self.set_options(["点好了", "不办了"], f"尚有{orders_mod.cn(len(self.slips))}道，待君上在游戏里点", [self.clicked, self.drop_slips])


    def rule(self, yes: bool):
        ds, self.awaiting = self.awaiting, []
        if yes:
            self.dispatch(ds, self.game)
        else:
            self.record("秘书", "遵旨，此事作罢。")

    def dispatch(self, ds, g):
        if not self.game_hwnd:
            return self.record("秘书", "游戏未在运行，手令无处可递。待开了局，请再吩咐一次。", g=g)
        led = self.ledger
        if not self.cfg.get("direct_orders"):
            self.slips += led.issue(ds, g.date, self.hb, by_hand=True)
            self.say("史馆", "请到游戏里打开户部，点窗口右侧的“手令”：" + "；".join(orders_mod.where(d) for d in ds) + "。下次存档后回奏。")
            return self._show_awaiting()
        rows = led.issue(ds, g.date, self.hb)

        def done(r, err):
            if isinstance(err, orders_mod.Undelivered):
                self.record("秘书", str(err), g=g)
            elif err:
                self.record("秘书", "传令出了岔子，未必都递到了，候下次存档查明。", g=g)
            else:
                self.say("史馆", "手令已递户部，下次存档后回奏。")
        self.job(lambda: led.send(rows), done)

    def clicked(self):
        self.slips = []
        self.set_options([])
        self.give_back()

    def drop_slips(self):
        for x in self.slips:
            x["state"] = "void"
        self.ledger.save()
        self.slips = []
        self.set_options([])
        self.say("史馆", "这几道手令作罢。")

    def try_direct(self):
        """发一道什么也不改的空令，看游戏收不收得到直接投来的按键。"""
        if self.cfg.get("direct_orders"):
            self.set_cfg(direct_orders=False)
            return self.say("史馆", "已改回自己点手令。")
        if not self.game_hwnd or not self.hb or not self.game:
            return self.say("史馆", "须先开着装了“户部”的一局，并已存过一次档，才好试。")
        led = self.ledger
        rows = led.issue([{"cmd": "ping", "n": 0}], self.game.date, self.hb)

        def done(r, err):
            self.say("史馆", f"没有试成：{err}" if err else "试令已投。若收到，游戏上方会亮出“试令：已办”；下次存档核实后自动改用直接传令，收不到则照旧由君上自己点。")
        self.job(lambda: (time.sleep(.6), led.send(rows)), done)

    def _reports(self):
        """新存档到了：查前令办得如何。"""
        led = self.ledger
        told, again = led.settle(self.hb)
        pings = [x for x, _ in told if x["cmd"] == "ping"]
        if pings:
            ok = any(x["state"] == "done" for x in pings)
            told = [x for x in told if x[0]["cmd"] != "ping"]
            self.set_cfg(direct_orders=ok)
            self.say("史馆", "直接传令走得通，今后手令不必自己点。" if ok else "游戏没有收到试令，手令仍由君上自己点。")
        if self.cfg.get("direct_orders") and any(x["state"] == "lost" and "seq" in x for x, _ in told):
            self.set_cfg(direct_orders=False)
            self.say("史馆", "直接传令有一道没有回音，暂改回自己点。")
        if told:
            self.record("秘书", "回奏：" + ("" if len(told) == 1 else "\n") + "\n".join(f"{orders_mod.say(r)}——{t}。" for r, t in told))
            self.ping()
        if again and self.game_hwnd:
            self.job(lambda: led.send(again), lambda r, err: None)

    def _ask(self, g, text, asked, shot):
        q = f"（答你方才所问“{asked}”）{text}" if asked else text
        self._set_shot(None)
        self.give_back()

        def done(r, err):
            self._stream_end()
            if err:
                self.say("史馆", str(err))
            elif self.game is g:
                self.record("史官", r, g=g)
                self.ping()
            else:
                g.note("史官", r)
            self._show_awaiting()
        self.job(lambda: self.brain.ask(g, q, self._on_text, shot), done)

    def write(self, kind):
        if not self.game:
            return self.say("史馆", "尚未读到存档，无从下笔。")
        g = self.game
        role = "编年史" if kind == "chapter" else "定论"
        self.show("起居")
        self.say("史馆", "史官展卷落笔，约需半分钟…")

        def done(r, err):
            self._stream_end()
            if err:
                self.say("史馆", str(err))
            else:
                self.record(role, r, g=g)
                self.ping()
        self.job(lambda: getattr(self.brain, kind)(g, self._on_text), done)

    def _on_text(self, text):
        self.post(lambda: self._stream(text))

    def _stream(self, text):
        x = self.chat
        x.configure(state="normal")
        if not self.stream_open:
            x.mark_set("stream", "end-1c")
            x.mark_gravity("stream", "left")
            self.stream_open = True
        x.delete("stream", "end-1c")
        x.insert("end", "史官\n", "who")
        x.insert("end", text + "\n")
        x.configure(state="disabled")
        x.see("end")

    def _stream_end(self):
        if self.stream_open:
            self.chat.configure(state="normal")
            self.chat.delete("stream", "end-1c")
            self.chat.configure(state="disabled")
            self.stream_open = False

    def ping(self):
        if self.collapsed or not self.visible:
            self.unread = True
        self._header()

    def record(self, role, text, g=None):
        g = g or self.game
        rec = g.note(role, text)
        if g is self.game:
            self._append(rec)

    def say(self, role, text):
        """只显示，不入史册。"""
        self._append({"role": role, "text": text, "date": ""})

    def _append(self, r):
        keep = None
        if self.stream_open:  # 正在流式输出时，把新消息插在它前面
            keep = self.chat.get("stream", "end-1c")
            self._stream_end()
        x = self.chat
        x.configure(state="normal")
        role = r["role"]
        if role == "史馆":
            x.insert("end", (f"{r['date']}　" if r["date"] else "") + r["text"] + "\n", "dim")
        else:
            x.insert("end", f"{role}　{r['date']}\n", "who")
            self._rich(x, r["text"] + "\n", ("me",) if role == "君上" else ())
        x.configure(state="disabled")
        x.see("end")
        if keep:
            self._stream(keep.split("\n", 1)[-1].rstrip("\n"))

    def _rich(self, x, text, tags=()):
        pos = 0
        for m in REF.finditer(text):
            x.insert("end", text[pos:m.start()], tags)
            t = f"ref{m.group(1)}"
            x.insert("end", f"[{m.group(1)}]", ("ref", t))
            x.tag_bind(t, "<Button-1>", lambda e, n=int(m.group(1)): self.cite(n))
            pos = m.end()
        x.insert("end", text[pos:], tags)

    def cite(self, n):
        e = next((e for e in (self.game.events if self.game else []) if e["id"] == n), None)
        if e:
            self._foot(f"[{n}] {e['date']} {e['text']}", C.ink)

    def _load_history(self):
        x = self.chat
        self.stream_open = False
        x.configure(state="normal")
        x.delete("1.0", "end")
        x.configure(state="disabled")
        if not self.game:
            self.say("史馆", "史馆初开。在游戏里存一次档（或等下一次自动存档），史官便会开卷。")
            if setup_game.current() != setup_game.WANT and not melt.available():
                self.say("史馆", "存档格式尚未设置，史官读不懂默认的二进制存档。请退出游戏后运行“首次设置.bat”。")
            return
        for r in self.game.chronicle(40):
            self._append(r)

    def set_options(self, opts, head="票拟，圈选即批", cmds=None):
        """cmds 不给，则点哪条就当玩家说了哪句。"""
        self.opts, self.opts_head, self.opts_cmds = list(opts), head, cmds
        for c in self.options.winfo_children():
            c.destroy()
        if opts:
            self._label(self.options, head, self.f_small, C.red if self.awaiting else C.dim, anchor="w").pack(fill="x", pady=(self.px(5), 0))
        for i, o in enumerate(opts):
            b = self._button(self.options, "○ " + o, cmds[i] if cmds else lambda o=o: self.send(o), C.ink, C.paper, self.f_body, 4, 2)
            b.configure(anchor="w", justify="left", wraplength=self.px(self.size[0] - 80))
            b.pack(fill="x")
        if not opts:  # 空框架不会自动收缩
            tk.Frame(self.options, bg=C.paper, height=1).pack()

    def take_shot(self):
        if self.shot:
            return self._set_shot(None)
        if not self.game_hwnd:
            return self.say("史馆", "游戏未在运行，无画面可截。")
        png = winapi.grab_game(self.game_hwnd, self.hwnd)
        if not png:
            return self.say("史馆", "游戏画面被别的窗口挡住了，未截图。")
        self._set_shot(png)
        self.focus_entry()

    def _set_shot(self, png):
        self.shot = png
        self.cam.configure(text="已附 ×" if png else "附图", fg=C.red if png else C.dim)

    # ---------- 各页 ----------
    def show(self, name):
        self.tab = name
        for n, b in self.tabs.items():
            b.configure(fg=C.paper if n == name else C.dim, bg=C.red if n == name else C.paper)
        for n, x in self.texts.items():
            x.pack_forget()
        self.texts[name].pack(fill="both", expand=True)
        if name == "起居":  # 票拟只在起居页出现
            self.options.pack(side="bottom", fill="x", padx=self.px(8), before=self.mid)
        else:
            self.options.pack_forget()
        if name == "起居":
            self.chat.see("end")
        else:
            self._render(name)

    def refresh(self):
        self._header()
        self._foot()
        if self.tab != "起居":
            self._render(self.tab)

    def _header(self):
        g = self.game
        if g and g.timeline:
            y, _, md = g.timeline[-1]["date"].partition(".")
            self.sub.configure(text=f"{y} 年 {md.replace('.', ' 月 ')} 日")
        else:
            self.sub.configure(text="候档")
        self.title.configure(text="\n".join(self._book()))
        self._draw_cover()
        self.dot.delete("all")
        c = C.red if self.unread else C.gold if self.busy else C.green if self.game_hwnd else C.dim
        d = self.px(10)
        self.dot.create_oval(1, 1, d - 2, d - 2, fill=c, outline="")

    def _foot(self, text=None, fg=None):
        if text is None:
            if self.through:
                text = f"鼠标穿透中，按 {self.cfg['hotkey']} 解除"
            elif self.busy:
                text = "史官落笔中…"
            elif self.parse_note:
                text = self.parse_note
            elif not self.game_hwnd:
                text = "游戏未运行　可翻阅旧史"
            else:
                text = f"{self.cfg['hotkey']} 唤史官　Esc 回游戏"
        self.foot.configure(text=text, fg=fg or C.dim, wraplength=self.px(self.size[0] - 72))

    def _render(self, name):
        x = self.texts[name]
        top = x.yview()[0]
        x.configure(state="normal")
        for c in x.winfo_children():
            c.destroy()
        x.delete("1.0", "end")
        g = self.game
        if not g or not g.timeline:
            x.insert("end", "尚未开卷。", "dim")
        else:
            {"国势": self._r_nation, "财富": self._r_wealth, "纪事": self._r_events, "主义": self._r_ideology, "利维坦": self._r_leviathan, "誓言": self._r_oath}[name](x, g)
        x.configure(state="disabled")
        if name in ("纪事", "国势", "财富"):
            x.yview_moveto(top)

    def _link(self, x, text, cmd, tag="brass"):
        n = f"l{len(x.tag_names())}"
        x.insert("end", text, (tag, n))
        x.tag_bind(n, "<Button-1>", lambda e: cmd())

    def _r_events(self, x, g):
        def flip():
            self.show_all = not self.show_all
            self._render("纪事")
        self._link(x, "只看要事\n" if self.show_all else "显示常事\n", flip)
        for w in g.snapshot().get("strife") or []:
            self._strife(x, w)
        evs = sorted(g.search(limit=10**6, min_level=1 if self.show_all else 2), key=lambda e: (date_key(e["date"]), e["id"]), reverse=True)
        year = None
        for e in evs[:300]:
            y = e["date"].split(".")[0]
            if y != year:
                x.insert("end", f"{y} 年\n", "title")
                year = y
            md = ".".join(e["date"].split(".")[1:])
            big = e["level"] == 3
            x.insert("end", "○ " if big else "　 ", "seal")  # 大事朱圈
            x.insert("end", f"{md}　{e['kind']}　", "dim")
            x.insert("end", e["text"] + "\n")

    def _strife(self, x, w):
        """眼下的内战：朝廷与叛党左右对照。"""
        gd, px, c, r = self.gd, self.px, w["court"], w["rebel"]
        if not r:
            x.insert("end", f"内乱酝酿　{w['progress']:.0%}\n", "title")
            return x.insert("end", strife.plot_text(w, gd, self.game.date) + "\n\n")
        x.insert("end", f"内战：{r['name']}\n", "title")
        side, _ = strife.leaning(w, gd)
        name = lambda p: p["name"] if p else "不详"  # noqa: E731
        who = lambda s: "、".join(gd.name(i["ig"]) for i in s["gov"][:3]) or "无"  # noqa: E731
        mood = lambda s: "难分新旧" if side is None else "进步" if side == s else "守旧"  # noqa: E731
        rows = [("", "朝廷" + ("（我）" if w["me"] == "court" else ""), "叛党" + ("（我）" if w["me"] == "rebel" else "")),
                ("法度", mood("court"), mood("rebel")), ("国体", gd.name(c["government"]), gd.name(r["government"])),
                ("主政", name(c["ruler"]), name(r["ruler"])), ("执政", who(c), who(r))]
        rows += [(gd.name(d["group"]), gd.name(d["court"]), gd.name(d["rebel"])) for d in strife.disputes(w, gd)[:6]]
        rows += [(AXIS_NAME[a], f"{p:+d}", f"{q:+d}") for a, p, q in strife.axes_gap(w)]
        rows += [("人口", *(f"{s['pop'] / 1e4:,.0f} 万" for s in (c, r))), ("在伍", *(f"{s['soldiers'] / 1e4:.1f} 万" for s in (c, r))),
                 ("死者", *(f"{s.get('dead', 0) / 1e4:.1f} 万" for s in (c, r)))]
        if c.get("support") is not None and r.get("support") is not None:
            rows.append(("战意", f"{c['support']:.0f}", f"{r['support']:.0f}"))
        cv, wd = self._canvas(x, 21 * len(rows) + 4), px(self.cw)
        for i, (k, a, b) in enumerate(rows):
            y = px(21 * i + 11)
            f = self.f_body if i < 2 else self.f_small
            red = i == 1 and side
            cv.create_text(0, y, text=a, font=f, fill=C.red if red == "court" else C.ink, anchor="w")
            cv.create_text(wd / 2, y, text=k, font=self.f_small, fill=C.dim)
            cv.create_text(wd, y, text=b, font=f, fill=C.red if red == "rebel" else C.ink, anchor="e")
            cv.create_line(0, y + px(10), wd, y + px(10), fill=C.line)
        log = aftermath.log(self.game, w["key"])
        if len(log) > 1:
            self._duel(x, "战意", log, lambda v: v["support"], "{:.0f}".format)
            self._duel(x, "累计死者", log, lambda v: v["dead"], lambda v: f"{v / 1e4:.1f} 万")
            x.insert("end", "墨线朝廷，朱线叛党。" + aftermath.trend_text(log) + "\n", "dim")
        for k, t in (("挑起者", strife.makers(w, gd)), ("由来", strife.movement(w["movement"], gd) if w["movement"] else ""), ("起因", strife.cause_text(w, gd)),
                     ("助朝廷", "、".join(c.get("allies") or [])), ("助叛党", "、".join(r.get("allies") or []))):
            if t:
                x.insert("end", k + "　", "brass")
                x.insert("end", t + "\n")
        ax = "；".join(f"{AXIS_NAME[a]}以负为{AXES[a][0]}、正为{AXES[a][1]}" for a, *_ in strife.axes_gap(w))
        x.insert("end", "法度新旧依游戏所标进步度" + (f"。{ax}，只按法律算" if ax else "") + "\n\n", "dim")

    def _duel(self, x, title, rows, get, fmt):
        """朝廷与叛党两条线，横轴为时间。"""
        from .ideology import years_between
        rows = [r for r in rows if get(r["court"]) is not None and get(r["rebel"]) is not None]
        if len(rows) < 2:
            return
        px, w, h = self.px, self.cw, 92
        c = self._canvas(x, h)
        d0, span = rows[0]["date"], years_between(rows[0]["date"], rows[-1]["date"]) or 1
        vals = [get(r[k]) for r in rows for k in strife.SIDES]
        lo, hi = min(0, *vals), max(1, *vals)
        X = lambda d: px(2 + years_between(d0, d) / span * (w - 62))  # noqa: E731
        Y = lambda v: px(26 + (hi - v) / (hi - lo) * (h - 50))  # noqa: E731
        c.create_text(0, px(8), text=title, font=self.f_small, fill=C.gold, anchor="w")
        c.create_line(0, Y(0), px(w - 58), Y(0), fill=C.edge)
        ends = {k: Y(get(rows[-1][k])) for k in strife.SIDES}
        if abs(ends["court"] - ends["rebel"]) < px(16):  # 两线末端相近时，数字上下错开
            mid, up = sum(ends.values()) / 2, "court" if ends["court"] <= ends["rebel"] else "rebel"
            ends = {k: mid + (-px(8) if k == up else px(8)) for k in ends}
        for k, col in (("rebel", C.red), ("court", C.ink)):
            c.create_line([z for r in rows for z in (X(r["date"]), Y(get(r[k])))], fill=col, width=px(2), joinstyle="round")
            c.create_text(px(w), ends[k], text=fmt(get(rows[-1][k])), font=self.f_small, fill=col, anchor="e")
        c.create_text(0, px(h - 8), text=d0, font=self.f_small, fill=C.dim, anchor="w")
        c.create_text(px(w - 58), px(h - 8), text=rows[-1]["date"], font=self.f_small, fill=C.dim, anchor="e")

        def tip(e):
            r = min(rows, key=lambda r: abs(X(r["date"]) - e.x))
            self._foot(f"{r['date']}　{title}　朝廷 {fmt(get(r['court']))}，叛党 {fmt(get(r['rebel']))}", C.ink)
        c.bind("<Motion>", tip)
        c.bind("<Leave>", lambda e: self._foot())

    def _canvas(self, x, h):
        c = tk.Canvas(x, width=self.px(self.cw), height=self.px(h), bg=C.paper, highlightthickness=0, cursor="arrow")
        x.window_create("end", window=c)
        x.insert("end", "\n")
        c.bind("<MouseWheel>", lambda e: x.yview_scroll(-e.delta // 60, "units"))
        return c

    def _r_ideology(self, x, g):
        sc, px = g.timeline[-1]["score"], self.px
        x.insert("end", sc["label"] + "\n", "big")
        x.insert("end", f"“{sc['motto']}”\n", "brass")
        x.insert("end", f"把握 {sc['confidence']}%　近似：{sc['second']}\n", "dim")
        w = px(self.cw)
        for ax, (lo, hi) in AXES.items():
            v = sc["axes"][ax]
            c = self._canvas(x, 38)
            mid = w / 2
            c.create_text(0, px(8), text=lo, fill=C.ink if v < -14 else C.dim, font=self.f_small, anchor="w")
            c.create_text(w, px(8), text=hi, fill=C.ink if v > 14 else C.dim, font=self.f_small, anchor="e")
            c.create_text(mid, px(8), text=f"{AXIS_NAME[ax]} {v:+d}", fill=C.gold, font=self.f_small)
            y = px(24)
            c.create_line(0, y, w, y, fill=C.ink)
            for t in range(11):
                c.create_line(min(w - 1, w * t / 10), y - px(3), min(w - 1, w * t / 10), y, fill=C.dim)
            c.create_rectangle(min(mid, mid + v / 100 * mid), y - px(2), max(mid, mid + v / 100 * mid), y + px(2), fill=C.red, outline="")
            c.create_line(mid, y - px(6), mid, y + px(6), fill=C.ink)
            old = g.timeline[-2]["score"]["axes"][ax] if len(g.timeline) > 1 else v
            if abs(old - v) >= 2:  # 上次的位置
                ox = mid + old / 100 * mid
                c.create_polygon(ox, y + px(3), ox - px(3), y + px(8), ox + px(3), y + px(8), fill=C.gold)
            c.configure(cursor="hand2")
            c.bind("<Button-1>", lambda e, a=ax: self._pick_axis(a))
            if self.axis == ax:
                x.insert("end", "　".join(f"{k} {n:+d}" for k, n in sc["layers"][ax].items()) + "\n", "dim")
                for ev in sc["evidence"][ax]:
                    x.insert("end", f"{ev['value']:+4d}　", "brass")
                    x.insert("end", ev["text"] + "\n", "dim")
        x.insert("end", "点任一条轴看依据" + ("，三角为上次位置" if len(g.timeline) > 1 else "") + "\n", "dim")
        x.insert("end", f"言行一致度 {sc['consistency']}\n", "title")
        x.insert("end", (sc["hypocrisy"] + "。" if sc["hypocrisy"] else "法度与行事大体相符。") + "\n")
        tr = g.trajectory()
        if tr:
            x.insert("end", "演变\n", "title")
            x.insert("end", tr + "\n")

    def _pick_axis(self, a):
        self.axis = None if self.axis == a else a
        self._render("主义")

    def _r_leviathan(self, x, g):
        lv = g.timeline[-1]["leviathan"]
        old = g.timeline[-2]["leviathan"]["parts"] if len(g.timeline) > 1 else {}
        self._beast(self._canvas(x, 236), lv["parts"])
        x.insert("end", lv["portrait"] + "\n")
        for n, v in lv["parts"].items():
            d = v - old.get(n, v)
            x.insert("end", f"{n} {v}" + (f"（{d:+d}）" if d else "") + "　", "brass")
            x.insert("end", lv["basis"][n] + "\n", "dim")

    def _beast(self, c, p):
        """水墨兽面：身形、触手、牙、口、心、爪都随六项分数变化。"""
        px, w = self.px, self.cw
        k = .72 + .28 * p["体量"] / 100
        cx, cy = w / 2, 104

        def P(*pts, sx=1):
            return [px(v) for a, b in pts for v in (cx + sx * a * k, cy + b * k)]

        def ink(*pts, sx=1, wd=2.0, fill=None):
            c.create_line(P(*pts, sx=sx), smooth=True, width=px(wd), fill=fill or C.ink, capstyle="round")
        n, reach = 1 + round(p["触手"] / 100 * 4), .35 + .65 * p["触手"] / 100
        room = (cx - 8) / k
        for sx in (-1, 1):
            for i in range(n):  # 触手自两颊伸出，末端回卷
                y0 = -46 + i * 21
                x1 = min(room, 62 + (room - 62) * reach)
                e = -16 + i * 9
                ink((56, y0), ((56 + x1) / 2, y0 - 16), (x1, y0 + e), (x1 - 4, y0 + e + 13), (x1 - 15, y0 + e + 8), (x1 - 10, y0 + e + 1), sx=sx, wd=3 - i * .3)
            ink((8, -66), (26, -92), (52, -88), (58, -104), (44, -108), (42, -99), sx=sx, wd=3)  # 角
            r = 18 + 24 * p["手"] / 100  # 爪
            for j in range(4):
                a = 40 + j * r / 3.2
                ink((44, 62), (a, 74), (a + 5, 80 + r * .5), (a - 1, 88 + r * .5), sx=sx, wd=2.4)
            ink((12, -30), (24, -42), (44, -38), (50, -26), sx=sx, wd=3)  # 眉
            c.create_oval(P((20 * sx - 9, -30), (20 * sx + 9 + 8 * sx, -12)), outline=C.ink, width=px(1.6))
            c.create_oval(P((23 * sx - 3.5, -25), (23 * sx + 3.5, -17)), fill=C.ink, outline="")
        c.create_line(P((-8, -66), (-52, -62), (-64, -10), (-52, 44), (-24, 66), (0, 70), (24, 66), (52, 44), (64, -10), (52, -62), (8, -66)),
                      smooth=True, width=px(3), fill=C.ink)
        ink((-5, -6), (-9, 6), (0, 9), (9, 6), (5, -6))  # 鼻
        gape, half = 5 + 22 * p["胃口"] / 100, 38
        top = 20
        c.create_polygon(P((-half, top), (0, top - 5), (half, top), (half * .7, top + gape), (0, top + gape + 5), (-half * .7, top + gape)),
                         smooth=True, outline=C.ink, fill=C.slip, width=px(2))
        teeth, tl = 2 + round(p["牙齿"] / 100 * 6), 3 + 13 * p["牙齿"] / 100
        for i in range(teeth):
            a = -half * .72 + half * 1.44 * i / max(1, teeth - 1)
            c.create_polygon(P((a - 3.4, top - 2), (a + 3.4, top - 2), (a, top - 2 + tl)), fill=C.paper, outline=C.ink)
        h = 3 + 9 * p["心脏"] / 100  # 额上朱心
        c.create_polygon(P((0, -46 + h), (-h, -46 - h * .2), (-h * .5, -46 - h), (0, -46 - h * .45), (h * .5, -46 - h), (h, -46 - h * .2)), smooth=True, fill=C.red, outline="")

    # ---------- 国势 ----------
    def _r_nation(self, x, g):
        t, s, px = g.timeline[-1], g.snapshot(), self.px
        n = t.get("nation")
        if not n:
            return x.insert("end", "此局旧档未录国势，下次存档后便有。\n", "dim")
        old = (g.near() or {}).get("nation")
        w, h = px(self.cw), n["hdi"]
        c = self._canvas(x, 74)
        r = px(33)
        c.create_oval(px(3), px(4), px(3) + 2 * r, px(4) + 2 * r, outline=C.red, width=px(2.4))
        c.create_text(px(3) + r, px(4) + r, text=n["grade"], font=self.f_big, fill=C.red)
        c.create_text(px(84), px(22), text=f"国势 {n['total']:.0f} 分", font=self.f_big, fill=C.ink, anchor="w")
        if old:
            d = n["total"] - old["total"]
            c.create_text(px(84), px(46), text=f"较 {old['date']} {d:+.1f}", font=self.f_small, fill=C.ink, anchor="w")
            c.create_text(px(84), px(63), text=nation_mod.changes_text(old, n, 2) or "各项平稳", font=self.f_small, fill=C.dim, anchor="w")
        elif h:
            c.create_text(px(84), px(48), text=f"世界 {n['countries']} 国同场考较", font=self.f_small, fill=C.dim, anchor="w")

        self._total_curve(x, g)
        gr = nation_mod.growth(s["history"])
        pct = lambda v: "—" if v is None else f"{v:+.1%}"  # noqa: E731
        x.insert("end", "国内生产总值\n", "title")
        x.insert("end", nation_mod.money(n["gdp"]) + "\n", "big")
        x.insert("end", f"比去年同日 {pct(gr['yoy'])}　今年至今 {pct(gr['ytd'])}\n", "dim")
        avg = nation_mod.average(gr["years"])
        if avg and avg > .002:
            import math
            x.insert("end", f"近{'十' if len(gr['years']) >= 10 else ' ' + str(len(gr['years'])) + ' '}年年均 {pct(avg)}，约 {math.log(2) / math.log(1 + avg):.0f} 年翻一番\n", "dim")
        self._link(x, "● 每年　" if not self.half else "○ 每年　", lambda: self._nation_set(half=False), "bold")
        self._link(x, "● 每半年\n" if self.half else "○ 每半年\n", lambda: self._nation_set(half=True), "bold")
        rows = [(f"{y} 年{'下' if i else '上'}半年", str(y), v) for y, i, v in gr["halves"][-24:]] if self.half else [(f"{y} 年", str(y), v) for y, v in gr["years"][-24:]]
        if rows:
            self._bars(x, rows)
        else:
            x.insert("end", "满一期后方有增长率。\n", "dim")

        self._why(x, g, s)
        if h:
            x.insert("end", "发展指数\n", "title")
            x.insert("end", f"{h['value']:.2f}", "big")
            x.insert("end", f"　{h['of']} 国中第 {h['rank']}，居{h['tier']}\n", "dim")
            x.insert("end", f"健康 {h['健康']:.2f}　教育 {h['教育']:.2f}　收入 {h['收入']:.2f}\n", "dim")
            line = nation_mod.hdi_history(s["history"], nation_mod.config())
            line = [(f"{y} 年初", v) for y, v in line] + [("今", h["value"])]
            if len(line) > 2:
                self._line(x, line)
            x.insert("end", "仿联合国人类发展指数，以生活水准代替寿命\n", "dim")

        x.insert("end", "十项考课\n", "title")
        for k, i in n["items"].items():
            c = self._canvas(x, 45)
            c.configure(cursor="hand2")
            c.create_text(0, px(12), text=k, font=self.f_body, fill=C.ink, anchor="w")
            c.create_text(px(60), px(12), text=i["value"], font=self.f_small, fill=C.dim, anchor="w")
            c.create_text(w, px(12), text=f"第 {i['rank']}", font=self.f_small, fill=C.ink, anchor="e")
            y, end = px(29), w - px(66)
            c.create_line(0, y, end, y, fill=C.edge, width=px(4))
            c.create_line(0, y, max(1, end * i["score"] / i["max"]), y, fill=C.ink, width=px(4))
            c.create_text(w, y, text=f"{i['score']:.1f}/{i['max']:.0f}", font=self.f_small, fill=C.dim, anchor="e")
            c.bind("<Button-1>", lambda e, k=k: self._nation_set(item=None if self.item == k else k))
            if self.item == k:
                x.insert("end", i["basis"] + "。\n", "dim")
                f = {"规模": ("gdp", nation_mod.money), "富裕": ("gdp_pc", lambda v: f"{v:.2f} 镑"), "教育": ("literacy", "{:.0%}".format), "健康": ("sol", "{:.1f}".format),
                     "就业": ("unemployment", "{:.1%}".format), "公平": ("gini", "{:.2f}".format), "工业化": ("industry", "{:.0%}".format),
                     "城市化": ("urban", "{:.0%}".format), "科技": ("tech", "{} 项".format), "治理": ("radicals", "{:.1%}".format)}[k]
                for r in n["rivals"]:
                    x.insert("end", f"{r['name']}　{f[1](r[f[0]]) if r[f[0]] is not None else '不详'}\n", "brass")
        x.insert("end", f"点任一项看算法与列强对照。名次取自 {n['countries']} 个百万人口以上的国家，失业、基尼、激进派以低者为先。\n", "dim")
        x.insert("end", "每百名国民之中\n", "title")
        x.insert("end", "　".join(f"{k} {v}" for k, v in n["per100"].items()) + "\n")

    def _why(self, x, g, s):
        """GDP 涨跌的来由：与约一年前逐业对账。"""
        base = g.near()
        c = economy.compare(g.snapshot(base["date"]), s) if base and s.get("economy") else None
        x.insert("end", "因何涨跌\n", "title")
        if not c:
            return x.insert("end", "再有一次存档，便可逐业对账。\n", "dim")
        wan = lambda v: f"{v / 1e4:+,.0f} 万镑"  # noqa: E731
        x.insert("end", f"自 {c['from']} 至今：产量 {wan(c['volume'])}，物价 {wan(c['price'])}\n", "dim")
        names, w, px = economy.goods_names(s, self.gd), self.px(self.cw), self.px
        rows = [r for sign in (1, -1) for r in [r for r in c["types"] if r["delta"] * sign > 0][:4]]
        top = max((abs(r["delta"]) for r in rows), default=1)
        for r in rows:
            cv, neg = self._canvas(x, 43), r["delta"] < 0
            cv.create_text(0, px(11), text=self.gd.name(r["type"]), font=self.f_body, fill=C.ink, anchor="w")
            cv.create_text(w, px(11), text=wan(r["delta"]), font=self.f_small, fill=C.red if neg else C.ink, anchor="e")
            cv.create_line(0, px(24), max(2, w * .92 * abs(r["delta"]) / top), px(24), fill=C.red if neg else C.ink, width=px(3))
            cv.create_text(0, px(35), text=economy.cause(r, self.gd, names), font=self.f_small, fill=C.dim, anchor="w")
        st = [r for r in c["states"] if r["region"]]
        for lab, sign in (("增最多之州", 1), ("减最多之州", -1)):
            hit = [f"{self.gd.name(r['region'])} {wan(r['delta'])}" for r in st if r["delta"] * sign > 0][:3]
            if hit:
                x.insert("end", f"{lab}：{'，'.join(hit)}\n", "dim")

    def _total_curve(self, x, g):
        """国势总分的历年曲线，朱点为同期大事。"""
        pts = [(t["date"], t["nation"]["total"], f"国势 {t['nation']['total']:.0f} 分，{t['nation']['grade']}") for t in g.timeline if t.get("nation")]
        x.insert("end", "历年总分\n", "title")
        if len(pts) < 2:
            return x.insert("end", "自本次开卷起记，存档渐多便成曲线。\n", "dim")
        vals = [v for _, v, _ in pts]
        mid, half = (min(vals) + max(vals)) / 2, max(6, (max(vals) - min(vals)) / 2 + 1)
        evs = [e for e in g.search(limit=10**6, min_level=2) if e["level"] == 3 or "国势" == e["kind"]]
        self._curve(x, pts, evs, mid - half, mid + half, nation_mod.config()["grades"])
        x.insert("end", "朱点为大事，移上去看\n", "dim")

    def _curve(self, x, pts, evs, lo, hi, levels=()):
        """一条墨线。pts：(日期, 数值, 提示)；evs：标成朱点的大事；levels：(数值, 名称) 横虚线。"""
        from .ideology import years_between
        px, w, h = self.px, self.cw, 104
        c = self._canvas(x, h)
        d0, span = pts[0][0], years_between(pts[0][0], pts[-1][0]) or 1
        X = lambda d: px(6 + years_between(d0, d) / span * (w - 14))  # noqa: E731
        Y = lambda v: px(14 + (hi - v) / ((hi - lo) or 1) * (h - 44))  # noqa: E731
        for v, name in levels:
            if lo < v < hi:
                c.create_line(0, Y(v), px(w), Y(v), fill=C.line, dash=(3, 3))
                c.create_text(px(w), Y(v) - px(7), text=name, font=self.f_small, fill=C.dim, anchor="e")
        c.create_line([z for d, v, _ in pts for z in (X(d), Y(v))], fill=C.ink, width=px(2), joinstyle="round")
        c.create_line(0, px(h - 20), px(w), px(h - 20), fill=C.edge)
        c.create_text(0, px(h - 9), text=pts[0][0], font=self.f_small, fill=C.dim, anchor="w")
        c.create_text(px(w), px(h - 9), text=pts[-1][0], font=self.f_small, fill=C.dim, anchor="e")
        marks = []  # [横坐标, [大事]]，挤在一处的并为一点
        for e in evs:
            if years_between(d0, e["date"]) > 0:
                at = X(e["date"])
                if marks and at - marks[-1][0] < px(9):
                    marks[-1][1].append(e)
                else:
                    marks.append([at, [e]])

        def height(at):
            for (a, v0, _), (b, v1, _) in zip(pts, pts[1:]):
                if at <= X(b):
                    return Y(v0 + (v1 - v0) * max(0, min(1, (at - X(a)) / ((X(b) - X(a)) or 1))))
            return Y(pts[-1][1])
        for at, _ in marks:
            c.create_oval(at - px(4), height(at) - px(4), at + px(4), height(at) + px(4), fill=C.red, outline=C.paper, width=px(1.5))

        def tip(e):
            hit = min(marks, key=lambda m: abs(m[0] - e.x), default=None)
            if hit and abs(hit[0] - e.x) <= px(6):
                evs = sorted(hit[1], key=lambda v: -v["level"])
                text = "；".join(f"{v['date']} {v['text'].split('（')[0].rstrip('。')}" for v in evs[:2])
                return self._foot(text[:90] + (f"　等 {len(evs)} 事" if len(evs) > 2 else ""), C.ink)
            d, _, name = min(pts, key=lambda p: abs(X(p[0]) - e.x))
            self._foot(f"{d}　{name}", C.ink)
        c.bind("<Motion>", tip)
        c.bind("<Leave>", lambda e: self._foot())

    # ---------- 财富 ----------
    def _r_wealth(self, x, g):
        w, px, width = g.snapshot().get("wealth"), self.px, self.px(self.cw)
        if not w:
            return x.insert("end", "此局旧档未录财富，下次存档后便有。\n", "dim")
        past = g.rich_past()
        old = past["wealth"] if past else None
        if w["top1"] is not None:
            x.insert("end", "最富的百分之一，得全国所入\n", "title")
            x.insert("end", f"{w['top1']:.0%}", "big")
            if old and old["top1"] is not None:
                x.insert("end", f"　较 {past['date']} {(w['top1'] - old['top1']) * 100:+.1f} 个百分点", "dim")
            x.insert("end", "\n")
        if wealth.phase(w):
            self._season(x, w)
        x.insert("end", "三阶层：人与钱\n", "title")
        sh, most = wealth.shares(w), px(self.cw - 128)
        c = self._canvas(x, 45 * 3)
        for i, (k, name) in enumerate(wealth.STRATA.items()):
            y, (p, m, each) = 45 * i, sh[k]
            c.create_text(0, px(y + 18), text=name, font=self.f_body, fill=C.ink, anchor="w")
            for dy, v, col, lab in ((10, p, C.edge, f"人 {p:.1%}" if p < .1 else f"人 {p:.0%}"), (26, m, C.red if k == "upper" else C.ink, f"钱 {m:.0%}")):
                x0 = px(46)
                c.create_rectangle(x0, px(y + dy - 4), x0 + max(2, most * v), px(y + dy + 4), fill=col, outline="")
                c.create_text(x0 + max(2, most * v) + px(6), px(y + dy), text=lab, font=self.f_small, fill=C.dim if dy == 10 else C.ink, anchor="w")
            c.create_line(0, px(y + 43), width, px(y + 43), fill=C.line)
        times = wealth.gap(w)
        x.insert("end", "上层即贵族与资本家" + (f"，一人所入抵下层 {times:,.0f} 人\n" if times else "\n"), "dim")

        x.insert("end", "历年走势\n", "title")
        kinds = {"top1": "集中", "pool": "投资池", "cash": "国库", "debt": "国债"}
        for k, name in kinds.items():
            self._link(x, ("● " if self.purse == k else "○ ") + name + "　", lambda k=k: self._pick_purse(k), "bold")
        x.insert("end", "\n")
        key = self.purse
        say = (lambda v: f"最富 1% 得 {v:.1%}") if key == "top1" else (lambda v: f"{kinds[key]} {wealth.money(v)}")
        pts = [(t["date"], t["wealth"][key], say(t["wealth"][key])) for t in g.timeline if t.get("wealth") and t["wealth"][key] is not None]
        if len(pts) < 2:
            x.insert("end", "自此次起记，存档渐多便成曲线。\n", "dim")
        else:
            lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
            pad = max((hi - lo) * .12, .02 if key == "top1" else hi * .02, 1e-6)
            fmt = "{:.0%}".format if key == "top1" else wealth.money
            evs = [e for e in g.search(limit=10**6, min_level=2) if wealth.is_mark(e)]
            self._curve(x, pts, evs, max(0, lo - pad), hi + pad)
            x.insert("end", f"最低 {fmt(lo)}，最高 {fmt(hi)}。朱点为大事\n", "dim")

        x.insert("end", "钱堆在哪\n", "title")
        rows = [("投资池", "民间闲银", w["pool"], (old or {}).get("pool"), C.ink), ("国库现银", "朝廷", w["cash"], (old or {}).get("cash"), C.ink),
                ("国债", f"限 {wealth.money(w['limit'])}" if w.get("limit") else "朝廷所欠", w["debt"], (old or {}).get("debt"), C.red if w["debt"] else C.ink)]
        c = self._canvas(x, 40 * len(rows))
        for i, (name, note, v, was, col) in enumerate(rows):
            y = 40 * i
            c.create_text(0, px(y + 12), text=name, font=self.f_body, fill=C.ink, anchor="w")
            c.create_text(width, px(y + 12), text=wealth.money(v), font=self.f_num, fill=col, anchor="e")
            c.create_text(0, px(y + 29), text=note, font=self.f_small, fill=C.dim, anchor="w")
            if was is not None:
                c.create_text(width, px(y + 29), text=wealth.change(was, v), font=self.f_small, fill=C.dim, anchor="e")
            c.create_line(0, px(y + 38), width, px(y + 38), fill=C.line)
        if past:
            x.insert("end", f"增减均较 {past['date']}\n", "dim")
        self._houses(x, g, w, past)
        x.insert("end", "按语\n", "title")
        for line in wrap(wealth.remark(w, old, past["date"] if past else ""), width, lambda t, n: (self.f_num if n else self.f_body).measure(t)):
            for t, n in line:
                x.insert("end", t, "num" if n else ())
            x.insert("end", "\n")
        x.insert("end", "按人口组推算，细情可到起居页问史官\n", "dim")

    def _houses(self, x, g, w, past):
        """发家榜：公司、各地庄园与金融区名下产业的增减。"""
        x.insert("end", "发家榜\n", "title")
        up, down = wealth.ranking((g.snapshot(past["date"]) or {}).get("wealth"), w) if past else ([], [])
        rows = [(k, a, b) for k, a, b in up + down] or [(k, None, n) for k, n in list(w["holdings"].items())[:6]]
        if not rows:
            return x.insert("end", "公司、庄园、金融区名下尚无产业。\n", "dim")
        px, width = self.px, self.px(self.cw)
        c = self._canvas(x, 24 * len(rows) + 2)
        for i, (k, a, b) in enumerate(rows):
            y, d = px(24 * i + 12), b - (a if a is not None else b)
            text = f"{b:,} 级" + (f"　{'▲' if d > 0 else '▼'} {abs(d):,}" if d else "")
            name = wealth.house(k, self.gd)
            room = width - self.f_small.measure(text) - px(10)
            while len(name) > 4 and self.f_body.measure(name) > room:
                name = name.rstrip("…")[:-1] + "…"
            c.create_text(0, y, text=name, font=self.f_body, fill=C.ink, anchor="w")
            c.create_text(width, y, text=text, font=self.f_small, fill=C.red if d < 0 else C.ink if d else C.dim, anchor="e")
            c.create_line(0, y + px(11), width, y + px(11), fill=C.line)
        x.insert("end", (f"名下产业级数，自 {past['date']} 至今\n" if up or down else f"名下产业级数，自 {past['date']} 至今无增减\n" if past else "名下产业最多者，下次存档后可比增减\n"), "dim")

    def _season(self, x, w):
        """装了“户部”时：盛衰六步与六刻度。"""
        now, px, width = wealth.phase(w), self.px, self.px(self.cw)
        x.insert("end", f"市面：{wealth.PHASE[now]}\n", "title")
        c = self._canvas(x, 34)
        step = width / len(wealth.PHASE)
        c.create_line(step / 2, px(27), width - step / 2, px(27), fill=C.edge)
        for i, name in wealth.PHASE.items():
            at, on = step * (i - .5), i == now
            c.create_text(at, px(10), text=name, font=self.f_bold if on else self.f_small, fill=C.red if on else C.dim)
            r = px(5 if on else 2.5)
            c.create_oval(at - r, px(27) - r, at + r, px(27) + r, fill=C.red if on else C.edge, outline=C.paper)
        rows = wealth.gauges(w)
        c = self._canvas(x, 25 * len(rows) + 2)
        a, b = px(58), width - px(122)
        for i, q in enumerate(rows):
            y = px(25 * i + 13)
            c.create_text(0, y, text=q["name"], font=self.f_body, fill=C.ink, anchor="w")
            c.create_line(a, y, b, y, fill=C.ink)
            for t in range(5):
                c.create_line(a + (b - a) * t / 4, y - px(5 if t == 2 else 3), a + (b - a) * t / 4, y, fill=C.dim)
            at, hot = (a + b) / 2 + q["at"] * (b - a) / 2, abs(q["at"]) > .6
            c.create_polygon(at, y - px(1), at - px(5), y + px(8), at + px(5), y + px(8), fill=C.red if hot else C.ink)
            c.create_text(width - px(62), y, text=q["text"], font=self.f_small, fill=C.ink, anchor="e")
            c.create_text(width, y, text=q["mood"], font=self.f_small, fill=C.red if hot else C.dim, anchor="e")
        x.insert("end", "依户部奏报，或迟或失真\n", "dim")

    def _pick_purse(self, k):
        self.purse = k
        self._render("财富")

    def _nation_set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self._render("国势")

    def _bars(self, x, rows):
        px, w, h = self.px, self.cw, 118
        c = self._canvas(x, h)
        hi, lo = max(.01, max(v for *_, v in rows)), min(0, min(v for *_, v in rows))
        k = (h - 34) / (hi - lo)
        zero, step = 14 + hi * k, w / len(rows)
        for i, (name, year, v) in enumerate(rows):
            x0 = i * step
            c.create_rectangle(px(x0 + step * .14), px(zero - max(0, v) * k), px(x0 + step * .86), px(zero - min(0, v) * k) + 1,
                               fill=C.red if v < 0 else C.ink, outline="")
            hit = c.create_rectangle(px(x0), 0, px(x0 + step), px(h), fill="", outline="")
            c.tag_bind(hit, "<Enter>", lambda e, m=f"{name}　GDP {v:+.1%}": self._foot(m, C.ink))
            if i % 6 == 0:
                c.create_text(px(x0), px(h - 8), text=year, font=self.f_small, fill=C.dim, anchor="w")
        c.create_line(0, px(zero), px(w), px(zero), fill=C.dim)
        for v in {max(r[2] for r in rows), min(r[2] for r in rows)}:  # 只标最高与最低
            i = next(i for i, r in enumerate(rows) if r[2] == v)
            c.create_text(max(px(18), min(px(w - 18), px((i + .5) * step))), px(zero - v * k) + (px(8) if v < 0 else -px(8)), text=f"{v:+.1%}", font=self.f_small,
                          fill=C.red if v < 0 else C.ink)
        c.bind("<Leave>", lambda e: self._foot())

    def _line(self, x, pts):
        px, w, h = self.px, self.cw, 70
        c = self._canvas(x, h)
        lo, hi = min(v for _, v in pts), max(v for _, v in pts)
        X = lambda i: px(2 + i * (w - 6) / (len(pts) - 1))  # noqa: E731
        Y = lambda v: px(h - 24 - (v - lo) / ((hi - lo) or 1) * (h - 34))  # noqa: E731
        c.create_line(0, px(h - 18), px(w), px(h - 18), fill=C.edge)
        c.create_line([z for i, (_, v) in enumerate(pts) for z in (X(i), Y(v))], fill=C.ink, width=px(2), joinstyle="round")
        c.create_oval(X(len(pts) - 1) - px(3), Y(pts[-1][1]) - px(3), X(len(pts) - 1) + px(3), Y(pts[-1][1]) + px(3), fill=C.red, outline=C.paper)
        c.create_text(0, px(h - 8), text=f"{pts[0][0]} {pts[0][1]:.2f}", font=self.f_small, fill=C.dim, anchor="w")
        c.create_text(px(w), px(h - 8), text=f"{pts[-1][0]} {pts[-1][1]:.2f}", font=self.f_small, fill=C.dim, anchor="e")
        c.bind("<Motion>", lambda e: self._foot("{}　发展指数 {:.2f}".format(*pts[max(0, min(len(pts) - 1, round(e.x / px(w) * (len(pts) - 1))))]), C.ink))
        c.bind("<Leave>", lambda e: self._foot())

    def _seal(self, x):
        """国玺：朱文方印，印文随国名。"""
        name = self.game.snapshot()["player"]["name"]
        t = name + ("之宝" if len(name) % 2 == 0 else "国之宝") if len(name) <= 5 else "国之重宝"
        t += "" if len(t) % 2 == 0 else "印"
        rows, px = len(t) // 2, self.px
        c = self._canvas(x, 30 * rows + 22)
        x1, y0 = px(self.cw - 4), px(6)
        x0, y1 = x1 - px(66), y0 + px(30 * rows + 8)
        c.create_rectangle(x0, y0, x1, y1, outline=C.red, width=px(3))
        for i, ch in enumerate(t):  # 自右而左，自上而下
            c.create_text(x1 - px(19) - px(28) * (i // rows), y0 + px(19) + px(30) * (i % rows), text=ch, font=self.f_big, fill=C.red)

    def _r_oath(self, x, g):
        o = g.oath
        if o and o["status"] == "active":
            v = oath_mod.verdict(o)
            x.insert("end", o["name"] + "\n", "big")
            x.insert("end", o["text"] + "\n", "brass")
            x.insert("end", f"{o['sworn']} 立誓，已历 {v['years']} 年\n", "dim")
            c = self._canvas(x, 30)
            w = self.px(self.cw)
            c.create_text(0, self.px(8), text=f"信誉 {o['credit']:.0f}", fill=C.ink, font=self.f_small, anchor="w")
            c.create_text(w, self.px(8), text=v["title"], fill=C.gold, font=self.f_small, anchor="e")
            c.create_rectangle(0, self.px(20), w, self.px(24), fill=C.slip, outline="")
            c.create_rectangle(0, self.px(20), w * o["credit"] / 100, self.px(24), fill=C.gold if o["credit"] >= 50 else C.red, outline="")
            x.insert("end", "红线\n", "title")
            broken = {b["text"] for b in o["breaches"]}
            for r in o["red"]:
                x.insert("end", ("✕ 已犯　" if r["text"] in broken else "　 未犯　"), "seal" if r["text"] in broken else "jade")
                x.insert("end", r["text"] + "\n")
            x.insert("end", "志向\n", "title")
            for r in o["aim"]:
                off = r["text"] in o.get("drift", [])
                x.insert("end", "偏离　" if off else "在途　", "seal" if off else "jade")
                x.insert("end", r["text"] + "\n")
            if o["breaches"]:
                x.insert("end", "背誓录\n", "title")
                for b in o["breaches"][-8:]:
                    x.insert("end", f"{b['date']}　", "dim")
                    x.insert("end", f"{b['text']}：{b['fact']}\n")
            self._seal(x)
            if self.confirm == "renounce":
                x.insert("end", "此举将载入史册，不可更改。", "seal")
                self._link(x, "　确认背弃　", self._renounce, "seal")
                self._link(x, "　作罢\n", lambda: self._ask_confirm(None))
            else:
                self._link(x, "公开背弃此誓\n", lambda: self._ask_confirm("renounce"), "dim")
            return
        if o:
            x.insert("end", f"前誓“{o['name']}”已背弃，评为“{oath_mod.verdict(o)['title']}”。\n", "dim")
        if self.draft:
            d = self.draft
            x.insert("end", d["name"] + "\n", "big")
            x.insert("end", d["text"] + "\n", "brass")
            for t, rs in (("红线", d["red"]), ("志向", d["aim"])):
                if rs:
                    x.insert("end", t + "\n", "title")
                    for r in rs:
                        x.insert("end", "· " + r["text"] + "\n")
            x.insert("end", "\n")
            self._link(x, "立此誓　　", lambda: self._swear(d))
            self._link(x, "重拟\n", self._drop_draft, "dim")
            return
        x.insert("end", "立誓\n", "big")
        x.insert("end", "立下治国之志，史官便会以此绳君。触红线扣 25 信誉，偏离志向按年递减。\n", "dim")
        for p in oath_mod.presets():
            self._link(x, p["name"] + "\n", lambda p=p: self._set_draft(p), "title")
            x.insert("end", p["text"] + "\n", "dim")
        x.insert("end", "自拟誓言\n", "title")
        x.insert("end", "在下方输入框写下誓言，再点", "dim")
        self._link(x, "“拟成条款”\n", self._draft_custom)

    def _ask_confirm(self, v):
        self.confirm = v
        self._render("誓言")

    def _set_draft(self, p):
        self.draft = p
        self._render("誓言")

    def _drop_draft(self):
        self._set_draft(None)

    def _swear(self, d):
        self.game.swear(d)
        self.draft = None
        self.record("史馆", f"君上立誓“{d['name']}”：{d['text']}")
        self.refresh()

    def _renounce(self):
        self.confirm = None
        name = self.game.oath["name"]
        self.game.renounce()
        self.record("史馆", f"君上公开背弃“{name}”之誓。")
        self.refresh()

    def _draft_custom(self):
        text = self.entry.get().strip()
        if len(text) < 4:
            self.focus_entry()
            return self._foot("请先在输入框写下誓言", C.red)
        self.entry.delete(0, "end")

        def done(r, err):
            if err:
                self.entry.insert(0, text)
                self.say("史馆", str(err))
                self.post(lambda: self._foot(str(err), C.red))
            else:
                self._set_draft(r)
                self.show("誓言")
        self.job(lambda: self.brain.draft_oath(text), done)


def _log(e: Exception):
    import traceback
    paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(paths.DATA_DIR / "error.log", "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(traceback.format_exception(e)) + "\n")


def main(with_game=False) -> int:
    if not winapi.single_instance():
        if not with_game:
            winapi.message_box("史官已在值守。")
        return 0
    if not paths.game_dir():
        winapi.message_box("没有找到《维多利亚3》的安装目录。请在 config\\settings.json 里填写 game_dir。")
        return 1
    try:
        Overlay(GameData.load(), with_game=with_game).run()
    except Exception as e:
        _log(e)
        winapi.message_box(f"史官未能启动：{e}\n详情见 {paths.DATA_DIR / 'error.log'}")
        return 1
    return 0
