"""自画的那套组件，只有交易所用（用户：交易所的界面用自画的）。别的页面用 hubu_ui_kit 的原版组件。贴图仍由 hubu_ui_kit 画。"""
from hubu_ui_kit import CLEAR, T, bar, img, ind, txt


def nine(x, y, w, h, tex, b=8, **kw) -> str:
    return img(x, y, w, h, tex, spriteType="Corneredstretched", spriteborder=f"{{ {b} {b} }}", texture_density=2, **kw)


def bg(tex, b=8, extra="") -> str:
    return f'background = {{ texture = "{T}{tex}.dds" spriteType = Corneredstretched spriteborder = {{ {b} {b} }} texture_density = 2 {extra}}}\n'


def btn(x, y, w, h, text, tip, act, ok="", on="", kind="", size=0, vis="", inner="") -> str:
    """自画按钮。kind：空＝深蓝，teal＝选中，go＝红；on＝何时算选中。"""
    body = f"\tposition = {{ {x} {y} }}\n\tsize = {{ {w} {h} }}\n" + (f'\tvisible = "[{vis}]"\n' if vis else "")
    face = lambda t, v="": f'widget = {{ size = {{ 100% 100% }} alwaystransparent = yes {f"visible = {chr(34)}[{v}]{chr(34)} " if v else ""}{bg(t).strip()} }}\n'
    base = "btn" + (f"_{kind}" if kind else "")
    if on:
        body += ind(face(base, f"Not({on})") + face("btn_teal", on))
    else:
        body += ind(face(base))
    if ok:
        body += ind(face("btn_off", f"Not({ok})"))
    lab = txt(4, 0, w - 8, h, text, "hcenter", size=size, alwaystransparent="yes", elide="right") if text else ""
    if lab and ok:
        body += ind(lab.replace("textbox = {", f'textbox = {{ alpha = "[Select_float({ok}, \'(float)1\', \'(float)0.45\')]"', 1))
    else:
        body += ind(lab)
    body += ind(inner)
    hit = f'button = {{ size = {{ 100% 100% }} texture = "{T}glow.dds" alpha = 0 effectname = "NoHighlight"' + (f' using = tooltip_ne tooltip = "{tip}"' if tip else "")
    hit += (f' enabled = "[{ok}]"' if ok else "") + f' onclick = "[{act}]" state = {{ name = _mouse_hierarchy_enter alpha = 0.14 duration = 0.1 }} state = {{ name = _mouse_hierarchy_leave alpha = 0 duration = 0.1 }} }}\n'
    return "widget = {\n" + body + ind(hit) + "}\n"


def slider(x, y, w, value, act, tip, step=5, kind="tax", steps=100) -> str:
    """滑杆：看得见的是轨道和金把手，点得到的是上面一排透明小格，点哪格就拨到哪。act(值) 给出那一格的动作。"""
    n = steps // step
    k = 14
    if kind == "tax":
        s = nine(0, 9, w, 6, "track_teal", 3) + f'widget = {{ position = {{ 0 9 }} size = {{ {w} 6 }} alwaystransparent = yes\n{bar(0, 0, w, 6, value, "track_blue")}}}\n'
    else:
        s = nine(0, 8, w, 8, "track_dark", 3)
    s += bar(0, 0, w, 24, value, "clear", marker=f'icon = {{ size = {{ {k} 22 }} widgetanchor = center parentanchor = vcenter texture = "{T}{"knob" if kind == "tax" else "ball"}.dds" }}')
    c = w / n
    for i in range(n + 1):
        a = max(0, round(c * (i - .5)))
        b = min(w, round(c * (i + .5)))
        s += f'button = {{ position = {{ {a} 0 }} size = {{ {b - a} 24 }} texture = "{CLEAR}" effectname = "NoHighlight" using = tooltip_ne tooltip = "{tip}" onclick = "[{act(i * step)}]" }}\n'
    return f"widget = {{\n\tposition = {{ {x} {y} }}\n\tsize = {{ {w} 24 }}\n" + ind(s) + "}\n"
