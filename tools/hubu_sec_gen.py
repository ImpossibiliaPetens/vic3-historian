"""把 historian/orders.py 的手令表译成户部模组里的 hb_sec 各文件，保证秘书会说的与户部认得的是同一套。

用法：python -X utf8 tools/hubu_sec_gen.py   （改了那张表之后重跑；hb_sec 的脚本、界面、文字都不要手改）
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from historian.orders import (_A, AGAIN, CLOSED, DONE, GOING, KEYS, POLICY, RANGE, REFUSED, RESULT, SALT, SAME, SLOTS, STEP, UNKNOWN, WAIT, WHY, WHY_TEXT, TABS, choice, cost, label, tab, word, words)  # noqa: E402

HEAD = "# 秘书的手令。由 tools/hubu_sec_gen.py 据 historian/orders.py 译出，勿手改\n"
res = lambda r: f"set_local_variable = {{ name = hb_res value = {r} }}"  # noqa: E731


def block(text: str) -> str:
    """按花括号重新缩进；一行内自成一对的不拆。"""
    out, d = [], 0
    for line in (x.strip() for x in text.splitlines()):
        if not line:
            continue
        o, c = line.count("{"), line.count("}")
        if line.startswith("}"):
            d -= 1
            out.append("\t" * d + line)
            d += o - c + 1
        else:
            out.append("\t" * d + line)
            d += o - c
    assert d == 0, d
    return "\n".join(out) + "\n"


def case(pairs, last) -> str:
    """一串 if / else_if / else。"""
    out = ""
    for i, (cond, body) in enumerate(pairs):
        out += f"{'if' if not i else 'else_if'} = {{\nlimit = {{ {cond} }}\n{body}\n}}\n"
    return out + (f"else = {{\n{last}\n}}\n" if pairs else last + "\n")


def ready(o) -> bool:
    """所属模块并进 mod/hubu 没有。没有就回“尚未开办”，不引用不存在的效果；并入后重跑本程序即开。"""
    text = "".join(p.read_text(encoding="utf-8-sig") for p in (ROOT / "mod/hubu/common/scripted_effects").glob("*.txt") if p.name != "hb_sec.txt")
    return not o.part or o.act + (f"_{o.lo}" if o.kind == "policy" else "") + " = {" in text


def order(o) -> str:
    """一道令的办法：先看准不准，准了才办，不准记缘由。"""
    if not ready(o):
        return f"# {o.text}\nhb_sec_do_{o.name} = {{\n{res(CLOSED)}\n}}\n"
    why = case([(WHY[w][1], res(WHY[w][0])) for w in o.why], res(REFUSED))
    if o.kind == "goal":
        x = o.name.split("_")[0]
        k, lo, hi = STEP[x], *{"rate": (1, 20), "reserve": (5, 50), "margin": (10, 100)}[x]
        goal = f"value = local_var:hb_n {'add' if o.name.endswith('up') else 'subtract'} = 0" if o.name == "rate_to" else \
            f"value = var:hb_{x} {'add' if o.name.endswith('up') else 'subtract'} = {{ value = local_var:hb_n multiply = {k} }}"
        gate = {"rate": "NOT = { has_variable = hb_ready }", "reserve": "hb_has_bank = no", "margin": "hb_has_exchange = no"}[x]
        body = f"""set_local_variable = {{ name = hb_goal value = {{ {goal} min = {lo} max = {hi} }} }}
            if = {{
            limit = {{ {gate} }}
            {why.strip()}
            }}
            else_if = {{
            limit = {{ var:hb_{x} = local_var:hb_goal }}
            {res(SAME) if o.name == "rate_to" or not o.why else why.strip()}
            hb_sec_stop_{x} = yes
            }}
            else = {{
            set_variable = {{ name = hb_sec_goal_{x} value = local_var:hb_goal months = 24 }}
            {case([(f"has_variable = hb_cd_{x}", res(WAIT) + chr(10) + f"set_variable = {{ name = hb_sec_last_{x} value = var:hb_{x} }}")],
                  f"hb_sec_step_{x} = yes" + chr(10) + case([(f"has_variable = hb_sec_goal_{x}", res(GOING))], res(DONE)))}
            }}"""
    elif o.kind == "halt":
        body = case([("OR = { " + " ".join(f"has_variable = hb_sec_goal_{x}" for x in STEP) + " }", "hb_sec_halt = yes\n" + res(DONE))], res(SAME))
    elif o.kind == "switch":
        v = "hb_" + o.name
        extra = "hb_sec_halt = yes\n" if o.name == "del_money" else ""  # 交出去便不再续办旧令
        body = case([(f"{o.can} = no", res(REFUSED)), (f"var:{v} = local_var:hb_n", res(SAME))], f"{o.act} = yes\n{extra}{res(DONE)}")
    elif o.kind == "ping":
        body = res(DONE)
    elif o.kind == "policy":
        body = case([(f"local_var:hb_n = {i}", case([(f"NOT = {{ has_variable = hb_{o.name} }}", res(REFUSED)), (f"var:hb_{o.name} = {i}", res(SAME)),
                                                       (f"{o.can}_{i} = yes", f"{o.act}_{i} = yes\n{res(DONE)}")], res(REFUSED)))
                     for i in range(o.lo, o.hi + 1)], res(RANGE))
    else:
        cond = " ".join(x for x in ("hb_cannot_pay = yes" if o.kind == "crisis" else "", f"{o.can} = yes" if o.can else "") if x)
        body = case([(cond, f"{o.act} = yes\n{res(DONE)}")], why.strip())
    if o.hi:
        body = case([(f"OR = {{ local_var:hb_n < {o.lo} local_var:hb_n > {o.hi} }}", res(RANGE))], body)
    return f"# {o.text}\nhb_sec_do_{o.name} = {{\n{body}\n}}\n"


def shift(k: str) -> str:
    """旧结果依次后移。"""
    return "".join(f"if = {{\nlimit = {{ has_variable = hb_sec_{k}{i - 1} }}\nset_variable = {{ name = hb_sec_{k}{i} value = var:hb_sec_{k}{i - 1} }}\n}}\n" for i in range(SLOTS, 1, -1))


def effects() -> str:
    out = HEAD + f"""
# 唯一入口。scope:n 是十二位数：指令二、参数二、序号六、校验二。校验不符或旧号，一概不理
hb_sec_run = {{
if = {{
limit = {{ is_player = yes }}
set_local_variable = {{ name = hb_c value = {{ value = scope:n modulo = 100 }} }}
set_local_variable = {{ name = hb_b value = {{ value = scope:n subtract = local_var:hb_c divide = 100 }} }}
set_local_variable = {{ name = hb_t value = {{ value = local_var:hb_b add = {SALT} modulo = 97 }} }}
set_local_variable = {{ name = hb_s value = {{ value = local_var:hb_b modulo = 1000000 }} }}
set_local_variable = {{ name = hb_b value = {{ value = local_var:hb_b subtract = local_var:hb_s divide = 1000000 }} }}
set_local_variable = {{ name = hb_n value = {{ value = local_var:hb_b modulo = 100 }} }}
set_local_variable = {{ name = hb_o value = {{ value = local_var:hb_b subtract = local_var:hb_n divide = 100 }} }}
{res(UNKNOWN)}
if = {{
limit = {{ NOT = {{ has_variable = hb_sec_seq }} }}
set_variable = {{ name = hb_sec_seq value = 0 }}
}}
if = {{
limit = {{ local_var:hb_c = local_var:hb_t local_var:hb_s > var:hb_sec_seq }}
set_variable = {{ name = hb_sec_seq value = local_var:hb_s }}
"""
    out += "hb_sec_do = yes\n" + shift("l") + """set_variable = { name = hb_sec_l1 value = { value = local_var:hb_s multiply = 1000 add = local_var:hb_res } }
}
}
}

# 小窗里点的手令：scope:t 是 flag。表里没有的字一概不理；同一词两天内不重办
hb_sec_paste = {
if = {
limit = { is_player = yes hb_sec_known = yes }
"""
    out += case([(f"scope:t = flag:{t}", f"set_local_variable = {{ name = hb_o value = {o} }}\nset_local_variable = {{ name = hb_n value = {n} }}") for t, (o, n) in words().items()], res(UNKNOWN))
    out += f"""set_local_variable = {{ name = hb_w value = {{ value = local_var:hb_o multiply = 100 add = local_var:hb_n }} }}
if = {{
limit = {{ has_variable = hb_sec_wlast var:hb_sec_wlast = local_var:hb_w }}
{res(AGAIN)}
set_variable = {{ name = hb_sec_op value = local_var:hb_o }}
set_variable = {{ name = hb_sec_res value = local_var:hb_res }}
set_variable = hb_sec_show
}}
else = {{
hb_sec_do = yes
set_variable = {{ name = hb_sec_wlast value = local_var:hb_w days = 2 }}
if = {{
limit = {{ NOT = {{ has_variable = hb_sec_wn }} }}
set_variable = {{ name = hb_sec_wn value = 0 }}
}}
change_variable = {{ name = hb_sec_wn add = 1 }}
{shift("w")}set_variable = {{ name = hb_sec_w1 value = {{ value = var:hb_sec_wn multiply = 100 add = local_var:hb_o multiply = 1000 add = local_var:hb_res }} }}
}}
}}
}}

# 按 hb_o、hb_n 办事，结果放进 hb_res
hb_sec_do = {{
"""
    out += case([(f"local_var:hb_o = {o.code}", f"hb_sec_do_{o.name} = yes") for o in _A], res(UNKNOWN)) + """set_variable = { name = hb_sec_op value = local_var:hb_o }
set_variable = { name = hb_sec_res value = local_var:hb_res }
set_variable = hb_sec_show
}

"""
    out += "# 利率、准备金、保证金一月只动一档，说好几档就逐月办到。玩家中途自己动过手，便作罢\n"
    for x, k in STEP.items():
        out += f"""hb_sec_step_{x} = {{
if = {{
limit = {{ var:hb_{x} < var:hb_sec_goal_{x} hb_can_{x}_up = yes }}
hb_act_{x}_up = yes
}}
else_if = {{
limit = {{ var:hb_{x} > var:hb_sec_goal_{x} hb_can_{x}_down = yes }}
hb_act_{x}_down = yes
}}
set_variable = {{ name = hb_sec_last_{x} value = var:hb_{x} }}
if = {{
limit = {{ var:hb_{x} > {{ value = var:hb_sec_goal_{x} subtract = {k} }} var:hb_{x} < {{ value = var:hb_sec_goal_{x} add = {k} }} }}
hb_sec_stop_{x} = yes
}}
}}
hb_sec_stop_{x} = {{
if = {{
limit = {{ has_variable = hb_sec_goal_{x} }}
remove_variable = hb_sec_goal_{x}
}}
}}
"""
    out += "hb_sec_halt = {\n" + "".join(f"hb_sec_stop_{x} = yes\n" for x in STEP) + "}\nhb_sec_month = {\n"
    for x in STEP:
        out += f"""if = {{
limit = {{ has_variable = hb_sec_goal_{x} }}
if = {{
limit = {{ var:hb_{x} = var:hb_sec_last_{x} }}
hb_sec_step_{x} = yes
}}
else = {{ hb_sec_stop_{x} = yes }}
}}
"""
    out += """}

"""
    return out + "\n".join(order(o) for o in _A)


GUIS = HEAD + """
# 键入一位数字
hb_sec_key = {
scope = country
saved_scopes = { d }
is_shown = { is_player = yes }
is_valid = { is_player = yes has_variable = hb_sec_buf }
effect = { set_variable = { name = hb_sec_buf value = { value = var:hb_sec_buf multiply = 10 add = scope:d max = 1000000000000 } } }
}

# 起笔
hb_sec_open = {
scope = country
is_shown = { is_player = yes }
is_valid = { is_player = yes }
effect = { set_variable = { name = hb_sec_buf value = 0 } }
}

# 落款：把攒下的数交给唯一入口
hb_sec_close = {
scope = country
is_shown = { is_player = yes }
is_valid = { is_player = yes has_variable = hb_sec_buf }
effect = {
save_scope_value_as = { name = n value = var:hb_sec_buf }
remove_variable = hb_sec_buf
hb_sec_run = yes
}
}

# 小窗里点的手令；认得的词才办
hb_sec_word = {
scope = country
saved_scopes = { t }
is_shown = { is_player = yes }
is_valid = { is_player = yes hb_sec_known = yes }
effect = { hb_sec_paste = yes }
}

# 回执看过了
hb_sec_seen = {
scope = country
is_shown = { is_player = yes }
is_valid = { is_player = yes }
effect = { remove_variable = hb_sec_show }
}

# 唯一入口，也可直接带数调用
hb_sec_cmd = {
scope = country
saved_scopes = { n }
is_shown = { is_player = yes }
is_valid = { is_player = yes }
effect = { hb_sec_run = yes }
}
"""

RUN = "GetScriptedGui('{}').Execute(GuiScope.SetRoot(GetPlayer.MakeScope){}.End)"


def key(name: str, call: str) -> str:
    return f"""button = {{
        size = {{ 1 1 }}
        alpha = 0
        input_action = "hb_sec_{name}"
        onclick = "[{call}]"
        }}
        """


def keys_gui() -> str:
    """直接传令用的十二个键，藏在看不见的按钮上。另放一个文件：万一哪天游戏改了按键的规矩，不致连累小窗。"""
    keys = "".join(key(k, RUN.format("hb_sec_key", f".AddScope('d', MakeScopeValue('(CFixedPoint){k}'))") if k.isdigit() else RUN.format(f"hb_sec_{k}", "")) for k in KEYS)
    return HEAD + f"""
widget = {{
name = "hb_sec_keys"
visible = "[And(GetMetaPlayer.GetPlayedOrObservedCountry.IsValid, Not(GetMetaPlayer.IsObserver))]"
size = {{ 1 1 }}
layer = windows_layer
alwaystransparent = yes
{keys}}}
"""


def gui() -> str:
    """办完在屏幕上方亮一张小回执，六秒后收起；另有列着各道手令的小窗。"""
    return HEAD + f"""
widget = {{
name = "hb_sec_window"
visible = "[And(GetMetaPlayer.GetPlayedOrObservedCountry.IsValid, Not(GetMetaPlayer.IsObserver))]"
parentanchor = top|hcenter
position = {{ 0 118 }}
size = {{ 460 44 }}
layer = windows_layer
alwaystransparent = yes
widget = {{
visible = "[And(GetPlayer.MakeScope.Var('hb_sec_show').IsSet, Not(And(And(GetVariableSystem.Exists('hb_open'), Not(GetVariableSystem.Exists('hb_prov_open'))), GetVariableSystem.Exists('hb_sec_open'))))]"
size = {{ 100% 100% }}
alwaystransparent = yes
background = {{ using = default_background }}
state = {{
name = _show
duration = 6
on_finish = "[{RUN.format("hb_sec_seen", "")}]"
}}
textbox = {{
size = {{ 440 30 }}
parentanchor = center
align = center|nobaseline
elide = right
text = "hb_sec_line"
}}
}}
}}
""" + box()


def shown(k: str) -> str:
    """这一页现在开着没有；没点过页签时开头一页。"""
    v = "GetVariableSystem.HasValue('hb_sec_tab', '{}')"
    if k != next(iter(TABS)):
        return v.format(k)
    a, b, c = (v.format(x) for x in list(TABS)[1:])
    return f"Not(Or({a}, Or({b}, {c})))"


def tip(o, n) -> str:
    return f"hb_sec_tt_{o.code}" + (f"_{n}" if o.kind in ("policy", "switch") else "")


def panel() -> str:
    """每页各道手令一行；点哪个钮，下的就是哪一句写死的令。
    试过让玩家粘贴文字：编辑框的字读得出来显示，却存不进变量，拿来比较也不准（表外的词照样放行），所以改为点选。"""
    out, tall = "", 0
    for k in TABS:
        y, rows = 84, ""
        for o in (o for o in _A if not o.hidden and tab(o) == k and ready(o)):
            ns = list(range(o.lo, o.hi + 1))
            wide = len(ns) > 5
            rows += f"""textbox = {{
position = {{ 16 {y} }}
size = {{ 196 30 }}
align = left|nobaseline
elide = right
text = "hb_sec_row_{o.code}"
}}
"""
            w = 38 if o.kind == "goal" else 100 if len(ns) == 2 else 72 if len(ns) < 4 else 54
            for i, n in enumerate(ns):
                x, yy = (16 + i % 10 * 42, y + 32 + i // 10 * 32) if wide else (216 + i * (w + 4), y)
                rows += f"""button = {{
position = {{ {x} {yy} }}
size = {{ {w} 28 }}
using = default_button
using = fontsize_small
{f'raw_text = "{n}"' if o.kind == "goal" else f'text = "hb_sec_c_{o.code}_{n}"' if o.hi else 'text = "hb_sec_ok"'}
tooltip = "{tip(o, n)}"
onclick = "[{RUN.format("hb_sec_word", f".AddScope('t', MakeScopeFlag('{word({'cmd': o.name, 'n': n})}'))")}]"
}}
"""
            y += 96 if wide else 32
        if rows:
            tall = max(tall, y)
            out += f"""widget = {{
visible = "[{shown(k)}]"
size = {{ 100% 100% }}
alwaystransparent = yes
{rows}}}
"""
    return out, tall


def tabs() -> str:
    live = [k for k in TABS if any(not o.hidden and tab(o) == k and ready(o) for o in _A)]
    return "".join(f"""button = {{
position = {{ {16 + i * 108} 44 }}
size = {{ 104 32 }}
using = default_button
text = "hb_sec_tab_{k}"
enabled = "[Not({shown(k)})]"
onclick = "[GetVariableSystem.Set('hb_sec_tab', '{k}')]"
}}
""" for i, k in enumerate(live))


def box() -> str:
    rows, tall = panel()
    return f"""
# 手令小窗：开着户部时，窗口右侧有个小按钮；展开后分页列着各道手令，照秘书所说的点
widget = {{
name = "hb_sec_box"
visible = "[And(And(GetVariableSystem.Exists('hb_open'), Not(GetVariableSystem.Exists('hb_prov_open'))), And(GetMetaPlayer.GetPlayedOrObservedCountry.IsValid, Not(GetMetaPlayer.IsObserver)))]"
parentanchor = left|top
position = {{ 625 96 }}
size = {{ 452 {tall + 44} }}
layer = windows_layer
alwaystransparent = yes
button = {{
visible = "[Not(GetVariableSystem.Exists('hb_sec_open'))]"
using = default_button
size = {{ 80 34 }}
text = "hb_sec_title"
tooltip = "hb_sec_tt"
onclick = "[GetVariableSystem.Set('hb_sec_open', 'yes')]"
}}
widget = {{
visible = "[GetVariableSystem.Exists('hb_sec_open')]"
size = {{ 100% 100% }}
background = {{ using = default_background }}
textbox = {{
position = {{ 16 10 }}
size = {{ 380 28 }}
align = left|nobaseline
elide = right
text = "hb_sec_hint"
}}
button_icon_round = {{
position = {{ -10 8 }}
size = {{ 28 28 }}
parentanchor = right|top
onclick = "[GetVariableSystem.Clear('hb_sec_open')]"
blockoverride "icon" {{ texture = "gfx/interface/buttons/button_icons/close.dds" }}
}}
{tabs()}{rows}textbox = {{
visible = "[GetPlayer.MakeScope.Var('hb_sec_show').IsSet]"
position = {{ 16 {tall + 6} }}
size = {{ 420 28 }}
align = left|nobaseline
elide = right
text = "hb_sec_line"
state = {{
name = _show
duration = 6
on_finish = "[{RUN.format("hb_sec_seen", "")}]"
}}
}}
}}
}}
"""


KNOWN = HEAD + "\n# 小窗里点的手令在不在表里\nhb_sec_known = {\nOR = {\n" + "".join(f"scope:t = flag:{t}\n" for t in words()) + "}\n}\n"

PROFILE = HEAD + "input_context = {\n\tname = \"common\"\n" + "".join(
    f'\tinput_action = {{ name = "hb_sec_{k}" text = "hb_sec_title" scancode = {104 + v - 0x7C} }}\n' for k, v in KEYS.items()) + "}\n"

ON = HEAD + """
on_monthly_pulse_country = {
on_actions = { hb_on_sec }
}
hb_on_sec = {
effect = { hb_sec_month = yes }
}
"""


def cloc() -> str:
    text = lambda cond, key: f"text = {{\ntrigger = {{ {cond} }}\nlocalization_key = {key}\n}}\n"  # noqa: E731
    codes = {**{r: "" for r in RESULT}, **WHY_TEXT}
    return HEAD + ("\nhb_sec_said = {\ntype = country\nrandom_valid = no\n" + "".join(text(f"var:hb_sec_op = {o.code}", f"hb_sec_o_{o.code}") for o in _A)
                   + "text = {\nlocalization_key = hb_sec_o_0\n}\n}\n\nhb_sec_answer = {\ntype = country\nrandom_valid = no\n"
                   + "".join(text(f"var:hb_sec_res = {r}", f"hb_sec_r_{r}") for r in sorted(codes)) + "text = {\nlocalization_key = hb_sec_r_20\n}\n}\n")


SHORT = {"halt": "停办续办", "rate_up": "加息", "rate_down": "减息", "rate_to": "调整官定利率", "reserve_up": "提准备金", "reserve_down": "降准备金", "margin_up": "提炒股保证金", "margin_down": "降炒股保证金",
         "del_money": "钱法差事的委派", "del_debt": "国债差事的委派", "del_gran": "仓储差事的委派", "del_prov": "各省差事的委派", "pol_prov": "各省方针", "pol_money": "钱法方针", "pol_debt": "国债方针", "pol_gran": "仓储方针"}


def loc() -> str:
    rows = [("hb_sec_title", "手令"), ("hb_sec_line", "[GetPlayer.GetCustom('hb_sec_said')]：[GetPlayer.GetCustom('hb_sec_answer')]"), ("hb_sec_o_0", "手令"), ("hb_sec_hint", "照秘书所拟，点一下即下令"), ("hb_sec_ok", "办"), ("hb_sec_tt", "各道手令都列在此处，也可不经秘书自己点")]
    rows += [(f"hb_sec_tab_{k}", t) for k, t in TABS.items()]
    for o in (o for o in _A if not o.hidden):
        rows.append((f"hb_sec_row_{o.code}", label(o)))
        for n in range(o.lo, o.hi + 1) if o.kind in ("policy", "switch") else [o.lo]:
            c = cost({"cmd": o.name, "n": n}, {})
            t = "代价同加息、减息两行，看是往上调还是往下调" if o.name == "rate_to" else f"代价{c}" if c else "只停往后的，已动的不退" if o.kind == "halt" else o.hint
            rows.append((tip(o, n), t.replace("n=", "")))
            if o.kind in ("policy", "switch"):
                rows.append((f"hb_sec_c_{o.code}_{n}", choice(o, n)))
    rows += [(f"hb_sec_o_{o.code}", SHORT.get(o.name, o.text)) for o in _A]
    rows += [(f"hb_sec_r_{r}", t) for r, t in RESULT.items()]
    rows += [(f"hb_sec_r_{c}", "未办，" + t) for c, t in sorted(WHY_TEXT.items())]
    return "l_simp_chinese:\n" + "".join(f' {k}: "{t}"\n' for k, t in rows)


def files() -> dict[str, str]:
    c = "common/"
    return {k: v if "scripted_widgets" in k or k.endswith((".yml", ".profile")) else block(v) for k, v in {
        c + "scripted_effects/hb_sec.txt": effects(), c + "scripted_guis/hb_sec.txt": GUIS, c + "on_actions/hb_sec.txt": ON, c + "scripted_triggers/hb_sec.txt": KNOWN,
        c + "customizable_localization/hb_sec.txt": cloc(), "localization/simp_chinese/hb_sec_l_simp_chinese.yml": loc(),
        "gui/hb_sec.gui": gui(), "gui/hb_sec_keys.gui": keys_gui(), "gui/scripted_widgets/hb_sec.txt": "gui/hb_sec.gui = hb_sec_window\ngui/hb_sec.gui = hb_sec_box\ngui/hb_sec_keys.gui = hb_sec_keys\n", "input_profile/hb_sec.profile": PROFILE}.items()}


def main():
    for k, t in files().items():
        p = ROOT / "mod/hubu" / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8-sig", newline="\n")
        print(k)


if __name__ == "__main__":
    main()
