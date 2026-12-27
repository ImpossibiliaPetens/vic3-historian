"""界面组件：版式照 design/*样稿.html，按钮、底板、条、横条一律用原版组件（玩家装了界面模组也会跟着变），原版没有的才自画。五个页面的生成器都从这里取；交易所的按钮、底板、滑杆另用自画的，见 hubu_ui_own。

用法：python -X utf8 tools/hubu_ui_kit.py   （写出 mod/hubu/gfx/interface/hb_kit/*.dds）
长短会变的东西全靠引擎的 progressbar：叠放几条就是分段条，游标（marker）里放把手就是滑杆，竖着放一条、游标里放一小截斜线，二十三截连起来就是折线。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "mod/hubu/gfx/interface/hb_kit"
T = "gfx/interface/hb_kit/"
CLEAR = "gfx/interface/icons/generic_icons/transparent.dds"
GOLD, UP, DN = (217, 176, 106), (111, 196, 154), (232, 121, 106)
SLOPES = 48  # 图框高分几档；一截最多升降这么多档，共 2*48+1 种斜法
P = "GetPlayer.MakeScope"


# ---------- 拼装 ----------
def ind(s: str, n: int = 1) -> str:
    return "\n".join("\t" * n + l if l else l for l in s.strip("\n").splitlines()) + "\n"


def var(v: str, f: str = "0", s: str = P) -> str:
    return f"[{s}.Var('{v}').GetValue|{f}]"


def num(v: str, s: str = P) -> str:
    return f'"[FixedPointToFloat({s}.Var(\'{v}\').GetValue)]"'


def cmp(op: str, v: str, n, s: str = P) -> str:
    """op: ge gt le lt eq"""
    f = {"ge": "GreaterThanOrEqualTo", "gt": "GreaterThan", "le": "LessThanOrEqualTo", "lt": "LessThan", "eq": "EqualTo"}[op]
    return f"{f}_CFixedPoint({s}.Var('{v}').GetValue, '(CFixedPoint){n}')"


def both(*a: str) -> str:
    r = a[-1]
    for x in reversed(a[:-1]):
        r = f"And({x}, {r})"
    return r


def txt(x, y, w, h, body, al="left", fmt="", size=0, **kw) -> str:
    """body：以 [ 开头或含 @ 的当 raw_text，纯键名当 text。"""
    b = f'text = "{body}"' if body.replace("_", "").isalnum() or body.startswith("[") and "GetCustom" in body or body.startswith("[") and "GetName" in body else f'raw_text = "{body}"'
    e = "".join(f" {k} = {v}" for k, v in kw.items())
    return (f"textbox = {{ position = {{ {x} {y} }} size = {{ {w} {h} }} align = {al}|vcenter|nobaseline {b}"
            + (f' default_format = "{fmt}"' if fmt else "") + (f" fontsize = {size}" if size else "") + e + " }\n")


def img(x, y, w, h, tex, **kw) -> str:
    e = "".join(f" {k} = {v}" for k, v in kw.items())
    t = tex if "/" in tex or tex.startswith("[") else T + tex + ".dds"
    return f'icon = {{ position = {{ {x} {y} }} size = {{ {w} {h} }} texture = "{t}"{e} }}\n'


# 底板名 → 原版模板
PLATE = {"pit": "entry_bg_simple", "entry": "entry_bg_simple", "cell": "entry_bg_simple", "slab": "default_background", "tile": "expand_button_bg_dropdown", "bar": "default_header_bg"}
WIN = "background = { using = default_background }\n"  # 浮窗底
GRAPH = 'texture = "gfx/interface/graph/graph_frame.dds" spriteType = Corneredtiled spriteborder = { 2 2 } texture_density = 2 alpha = 0.85 modify_texture = { texture = "gfx/interface/backgrounds/default_bg_shading.dds" spriteType = Corneredstretched spriteborder = { 0 0 } blend_mode = overlay alpha = 0.7 }'  # 走势图底，同原版利润小图
EMPTY = 'texture = "gfx/interface/progressbar/progressbar_empty.dds" spriteType = Corneredtiled spriteborder = { 4 4 } texture_density = 2'
FRAME = 'texture = "gfx/interface/progressbar/progressbar_frame.dds" spriteType = Corneredstretched spriteborder = { 6 6 } texture_density = 2 margin = { 3 3 }'


def nine(x, y, w, h, tex, b=8, **kw) -> str:
    """一块底板。gold 是原版选中框，well 是空的进度条，frame 是进度条的框。"""
    if tex not in PLATE and tex not in ("gold", "well", "frame", "graph"):
        return img(x, y, w, h, tex, spriteType="Corneredstretched", spriteborder=f"{{ {b} {b} }}", texture_density=2, **kw)
    kw.setdefault("alwaystransparent", "yes")
    e = "".join(f" {k} = {v}" for k, v in kw.items())
    if tex == "gold":
        body = "icon = { using = highlighted_square_selection alwaystransparent = yes }"
    else:
        body = " ".join(f"background = {{ {s} }}" for s in {"well": (EMPTY, FRAME), "frame": (FRAME,), "graph": (GRAPH,)}.get(tex, (f"using = {PLATE.get(tex)}",)))
    return f"widget = {{ position = {{ {x} {y} }} size = {{ {w} {h} }}{e} {body} }}\n"


def bg(tex, b=8, extra="") -> str:
    if tex in PLATE:
        return f"background = {{ using = {PLATE[tex]} {extra}}}\n"
    return f'background = {{ texture = "{T}{tex}.dds" spriteType = Corneredstretched spriteborder = {{ {b} {b} }} texture_density = 2 {extra}}}\n'


def box(x, y, w, h, inner, tip="", vis="", extra="") -> str:
    return (f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} {h} }}\n" + (f'\tvisible = "[{vis}]"\n' if vis else "")
            + (f'\tusing = tooltip_ne\n\ttooltip = "{tip}"\n' if tip else "") + (f"\t{extra}\n" if extra else "") + ind(inner) + "}\n")


def sgui(name, scope=P, val=None) -> tuple[str, str]:
    s = f"GuiScope.SetRoot({scope})" + (f".AddScope('v', MakeScopeValue('(CFixedPoint){val}'))" if val is not None else "") + ".End"
    return f"GetScriptedGui('{name}').IsValid({s})", f"GetScriptedGui('{name}').Execute({s})"


def btn(x, y, w, h, text, tip, act, ok="", on="", kind="", size=0, vis="", inner="") -> str:
    """原版按钮。kind：go＝红；on＝何时套上选中框。"""
    s = f'button = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} {h} }}\n\tusing = {"red_button" if kind == "go" else "default_button"}\n' + (f'\tvisible = "[{vis}]"\n' if vis else "")
    s += (f'\tusing = tooltip_ne\n\ttooltip = "{tip}"\n' if tip else "") + (f'\tenabled = "[{ok}]"\n' if ok else "") + f'\tonclick = "[{act}]"\n'
    if text:
        s += "\t" + txt(4, 0, w - 8, h, text, "hcenter", size=size, alwaystransparent="yes", elide="right", fontsize_min=11, **({"alpha": f'"[Select_float({ok}, \'(float)1\', \'(float)0.7\')]"'} if ok else {}))
    s += ind(inner)
    if on:
        s += "\t" + nine(0, 0, w, h, "gold", visible=f'"[{on}]"')
    return s + "}\n"


def pm(x, y, s, w=30, plus=True, tip="", act="", ok="") -> str:
    """原版的圆加号、圆减号。"""
    return (f'button_icon_{"plus" if plus else "minus"}_action = {{ position = {{ {x} {y} }} size = {{ {s} {s} }}' + (f' using = tooltip_ne tooltip = "{tip}"' if tip else "")
            + (f' enabled = "[{ok}]"' if ok else "") + f' onclick = "[{act}]" }}\n')


def rnd(x, y, s, icon, tip, act, ok="", vis="", k=72) -> str:
    """原版圆按钮，中间放图标。"""
    return (f'button_icon_round_action = {{ position = {{ {x} {y} }} size = {{ {s} {s} }}' + (f' visible = "[{vis}]"' if vis else "") + f' using = tooltip_ne tooltip = "{tip}"'
            + (f' enabled = "[{ok}]"' if ok else "") + f' onclick = "[{act}]" blockoverride "icon" {{ texture = "{icon}" }} blockoverride "icon_size" {{ size = {{ {k}% {k}% }} }} }}\n')


VBAR = {"seg_teal": "default", "seg_gold": "gold", "seg_red": "bad"}


def pbar(x, y, w, h, value, tex, mx="1", bare=False) -> str:
    """原版进度条，连底带框。bare：不要底，叠在别的条上。"""
    return (f'{VBAR[tex]}_progressbar_horizontal = {{ position = {{ {x} {y} }} size = {{ {w} {h} }} alwaystransparent = yes blockoverride "values" {{ min = 0 max = {mx} value = {value} }}'
            + (' blockoverride "background" {}' if bare else "") + " }\n")


def bar(x, y, w, h, value, tex, mx="1", way="horizontal", marker="", **kw) -> str:
    e = "".join(f" {k} = {v}" for k, v in kw.items())
    d = f"direction = {way}"
    return (f'progressbar = {{ position = {{ {x} {y} }} size = {{ {w} {h} }} {d} min = 0 max = {mx} value = {value} skip_initial_animation = yes alwaystransparent = yes '
            f'noprogresstexture = "{CLEAR}" progresstexture = "{T}{tex}.dds" spriteType = Corneredstretched spriteborder = {{ 0 0 }}{e}{f" marker = {{ {marker.strip()} }}" if marker else ""} }}\n')


def stack(w, h, cums, scope=P, x=0, y=0, frame=True) -> str:
    """分段条：cums 是 [(变量, 贴图)]，变量存的是从左累计的份额 0–1，底下露出斜纹＝没收上来。"""
    s = f'icon = {{ size = {{ {w} {h} }} texture = "{T}hatch.dds" spriteType = Corneredtiled spriteborder = {{ 0 0 }} texture_density = 2 }}\n'
    s += "".join(bar(0, 0, w, h, num(v, scope), t) for v, t in reversed(cums))
    return f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} {h} }}\n\talwaystransparent = yes\n" + ind(s + (nine(0, 0, w, h, "frame", 4) if frame else "")) + "}\n"


MARK = 'icon = { size = { 40 20 } widgetanchor = center parentanchor = vcenter texture = "gfx/interface/progressbar/progressbar_marker.dds" }'


def slider(x, y, w, value, act, tip, step=5, kind="tax", steps=100) -> str:
    """滑杆：看得见的是轨道和金把手，点得到的是上面一排透明小格，点哪格就拨到哪。act(值) 给出那一格的动作。"""
    n = steps // step
    if kind == "tax":
        s = pbar(0, 7, w, 10, value, "seg_teal")
    else:
        s = pbar(0, 7, w, 10, value, "seg_gold")
    s += bar(0, 0, w, 24, value, "clear", marker=MARK)
    c = w / n
    for i in range(n + 1):
        a = max(0, round(c * (i - .5)))
        b = min(w, round(c * (i + .5)))
        s += f'button = {{ position = {{ {a} 0 }} size = {{ {b - a} 24 }} texture = "{CLEAR}" effectname = "NoHighlight" using = tooltip_ne tooltip = "{tip}" onclick = "[{act(i * step)}]" }}\n'
    return f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} 24 }}\n" + ind(s) + "}\n"


def gauge(x, y, w, value, rev=False, mx=100) -> str:
    return (f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} 20 }}\n\talwaystransparent = yes\n"
            + ind(img(0, 4, w, 12, "gauge_r" if rev else "gauge", spriteType="Corneredstretched", spriteborder="{ 10 6 }", texture_density=2)
                  + nine(0, 4, w, 12, "frame") + bar(0, 0, w, 20, value, "clear", mx, marker=MARK)) + "}\n")


def line(x, y, w, h, n, mid, slope, tex, scope=P, vis=None) -> str:
    """折线。n 截；mid(i)＝那一截中点高度 0–1 的变量，slope(i)＝斜法编号 1–49 的变量。贴图里线下带淡色，越出图框的裁掉。"""
    s, c = "", w / n
    for i in range(n):
        a, b = round(c * i), round(c * (i + 1))
        m = f'icon = {{ size = {{ {b - a} {2 * h} }} widgetanchor = center texture = "{T}{tex}.dds" framesize = {{ 16 256 }} frame = "[FixedPointToInt({scope}.Var(\'{slope(i)}\').GetValue)]" }}'
        t = bar(a, 0, b - a, h, num(mid(i), scope), "clear", way="vertical", marker=m)
        s += t.replace("progressbar = {", f'progressbar = {{ visible = "[{vis(i)}]"', 1) if vis else t
    return f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} {h} }}\n\tscissor = yes\n\talwaystransparent = yes\n" + ind(s) + "}\n"


def head(text, w=540, right="", size=0) -> str:
    """原版的分栏横条。"""
    return (f'default_header_properties = {{\n\tblockoverride "size" {{ size = {{ {w} 38 }} }}\n'
            + ind(txt(12, 0, w // 2, 38, text, fmt="#title", using="fontsize_large") + right) + "}\n")


# ---------- 画 ----------
def main() -> None:
    from PIL import Image, ImageDraw, ImageFilter
    OUT.mkdir(parents=True, exist_ok=True)
    h2 = lambda s: tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + ((int(s[6:8], 16),) if len(s) > 6 else (255,))

    def save(im, n):
        im.convert("RGBA").save(OUT / f"{n}.dds")

    def grad(w, h, stops, horiz=False):
        im = Image.new("RGBA", (w, h))
        d = ImageDraw.Draw(im)
        n = w if horiz else h
        for i in range(n):
            t = i / max(1, n - 1)
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if p0 <= t <= p1:
                    k = (t - p0) / (p1 - p0 or 1)
                    c = tuple(round(a + (b - a) * k) for a, b in zip(c0, c1))
                    break
            d.line(((i, 0), (i, h)) if horiz else ((0, i), (w, i)), fill=c)
        return im

    def rounded(im, r, edge=None, ew=2):
        w, h = im.size
        m = Image.new("L", (w * 4, h * 4), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
        im = im.copy()
        im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", (w, h), 0), m.resize((w, h), Image.LANCZOS)))
        if edge:
            e = Image.new("RGBA", (w * 4, h * 4), edge[:3] + (0,))
            ImageDraw.Draw(e).rounded_rectangle((ew * 2, ew * 2, w * 4 - 1 - ew * 2, h * 4 - 1 - ew * 2), max(0, r * 4 - ew * 2), outline=edge, width=ew * 4)
            im.alpha_composite(e.resize((w, h), Image.LANCZOS))
        return im
    flat = lambda w, h, c: Image.new("RGBA", (w, h), h2(c))
    three = lambda a, b, c, h=64, w=16: grad(w, h, [(0, h2(a)), (.48, h2(b)), (1, h2(c))])
    save(Image.new("RGBA", (8, 8), (0, 0, 0, 0)), "clear")
    save(flat(8, 8, "ffffff"), "glow")
    # 分段条
    save(three("3f66bd", "2b4b96", "213c7c"), "seg_blue")
    save(three("3f7e90", "28566a", "1f4656"), "seg_teal")
    save(three("8f3a3a", "7a2f30", "6a2627"), "seg_red")
    save(three("c98f2c", "9a6a1c", "6f4a10"), "seg_gold")
    save(three("69abbd", "4f8c9e", "3b7284"), "seg_sky")
    h = Image.new("RGBA", (40, 40), h2("241f1c"))
    d = ImageDraw.Draw(h)
    for k in range(-80, 80, 20):
        d.polygon([(k, 40), (k + 10, 40), (k + 50, 0), (k + 40, 0)], fill=h2("3a3530"))
    save(h, "hatch")
    save(rounded(Image.new("RGBA", (32, 32), (0, 0, 0, 0)), 6, h2("6b6552"), 2), "frame")
    save(rounded(grad(32, 64, [(0, h2("141512")), (1, h2("1f201c"))]), 6, h2("6b6552"), 2), "well")
    # 滑杆
    for n, a, b in (("track_blue", "5b84dd", "3557a8"), ("track_teal", "57a0b3", "2f6476"), ("track_dark", "55595b", "3a3f42")):
        im = grad(24, 12, [(0, h2(a)), (1, h2(b))])
        save(rounded(im, 5, h2("0d0f10"), 1) if n != "track_blue" else im, n)
    k = grad(56, 88, [(0, h2("f0cf90")), (.45, h2("c99a50")), (1, h2("8a6326"))])
    save(rounded(k, 14, h2("2a1f0d"), 4).resize((28, 44), Image.LANCZOS), "knob")
    k = grad(48, 80, [(0, h2("ecc987")), (1, h2("c79a52"))])
    save(rounded(k, 24, h2("2a1f0d"), 4).resize((24, 40), Image.LANCZOS), "ball")
    for n, a, b in (("gauge", "1e4f54", "5b2b2f"), ("gauge_r", "5b2b2f", "1e4f54")):
        save(rounded(grad(256, 24, [(0, h2(a)), (.45, h2("22282a")), (.55, h2("22282a")), (1, h2(b))], True), 12, h2("6d5a37"), 2), n)
    # 按钮、页签、底板
    for n, c, e, w in (("btn", "2b2f3f", "6d5a37", 2), ("btn_teal", "1f4a42", "d9b06a", 4), ("btn_go", "6b2a25", "d9b06a", 2), ("btn_off", "2a2b2b", "444444", 2),
                       ("chip", "d9b06a", "2a1f0d", 1), ("tile", "24302a", "474a40", 4)):
        a = h2(c)
        hi = tuple(min(255, v + 10) for v in a[:3]) + (255,)
        save(rounded(grad(48, 48, [(0, hi), (1, a)]), 6, h2(e), w), n)
    for n, c, e in (("tab", "262b2c", "4b4a45"), ("tab_on", "1f4a42", "d9b06a")):
        save(rounded(flat(64, 96, c), 14, h2(e), 3).crop((0, 0, 64, 80)), n)
    for n, c, e in (("pit", "171b1d", "4b4a45"), ("slab", "232a2c", "8a6c3c"), ("entry", "25272199", "3c3e36"), ("gold", "00000000", "d9b06a"), ("cell", "20282a", "0b0d0e")):
        im = flat(48, 48, c)
        ImageDraw.Draw(im).rectangle((0, 0, 47, 47), outline=h2(e), width=4 if n == "gold" else 2)
        save(im, n)
    b = grad(64, 72, [(0, h2("3b2024")), (1, h2("22171a"))])
    d = ImageDraw.Draw(b)
    d.rectangle((0, 0, 63, 1), fill=h2("8a6c3c"))
    d.rectangle((0, 70, 63, 71), fill=h2("8a6c3c"))
    save(b, "bar")
    for n, c in (("up", "70221c"), ("dn", "18523e"), ("ink_red", "943028"), ("ink_teal", "267a62"), ("gold_flat", "d9b06a"), ("white", "ece4d4"), ("rule", "3b4143"), ("blue_flat", "5a9bb5"), ("orange", "d98b52"), ("rust", "c8644f"),
                 ("green", "7fb58a"), ("purple", "b58ac4"), ("slate", "4f7f95"), ("stone", "8f8a7c"), ("pit_flat", "171b1d"), ("bronze", "6d5a37"), ("up_ink", "e8705c"), ("dn_ink", "5fb890")):
        save(flat(8, 8, c), n)
    # 三角：涨跌
    for n, c, up in (("tri_up", "e8705c", 1), ("tri_dn", "5fb890", 0)):
        t = Image.new("RGBA", (96, 96), h2(c)[:3] + (0,))
        ImageDraw.Draw(t).polygon([(8, 84), (88, 84), (48, 14)] if up else [(8, 14), (88, 14), (48, 84)], fill=h2(c))
        save(t.resize((24, 24), Image.LANCZOS), n)
    # 圆按钮
    r = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(r)
    d.ellipse((0, 0, 319, 319), fill=h2("8a7350"))
    d.ellipse((14, 14, 305, 305), fill=h2("15131f"))
    for i in range(130):
        t = i / 129
        c = tuple(round(a + (b - a) * t) for a, b in zip(h2("262438"), h2("4a4766")))
        d.ellipse((30 + i, 30 + i, 289 - i, 289 - i), fill=c)
    save(r.resize((80, 80), Image.LANCZOS), "round")
    # 折线截：每格 16×256，线过正中，升降 k 档；一档是图框高的 1/SLOPES
    ss = 4
    for n, c, fill, dash in (("ln_up", "e8705c", 41, 0), ("ln_dn", "5fb890", 41, 0), ("ln_gold", "d9b06a", 0, 1), ("ln_white", "ece4d4", 0, 0)):
        fr = 2 * SLOPES + 1
        im = Image.new("RGBA", (16 * fr, 256), h2(c)[:3] + (0,))
        for f in range(fr):
            dy = (f - SLOPES) * 128 / SLOPES * ss
            g = Image.new("RGBA", (16 * ss, 256 * ss), h2(c)[:3] + (0,))
            d = ImageDraw.Draw(g)
            y0, y1 = 128 * ss + dy / 2, 128 * ss - dy / 2
            if fill:
                d.polygon([(0, y0), (16 * ss, y1), (16 * ss, 256 * ss), (0, 256 * ss)], fill=h2(c)[:3] + (fill,))
            t = ss * (1.6 if not dash else 1.0)
            x0, x1 = (0, 16 * ss) if not dash else (0, 9 * ss)
            ya, yb = y0 + (y1 - y0) * x0 / (16 * ss), y0 + (y1 - y0) * x1 / (16 * ss)
            import math
            v = t / max(.12, math.cos(math.atan2(abs(y1 - y0), 16 * ss)))
            d.polygon([(x0, ya - v), (x1, yb - v), (x1, yb + v), (x0, ya + v)], fill=h2(c))
            im.paste(g.resize((16, 256), Image.LANCZOS), (16 * f, 0))
        save(im, n)


if __name__ == "__main__":
    main()
    print("画了", len(list(OUT.glob("*.dds"))), "张")
