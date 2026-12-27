"""省政页：挂进原版地区面板。

用法：python -X utf8 tools/hubu_state_tab.py
- 写出 gui/hubu_gov.gui（省政页本身）、脚本、文字、饼图底片，进仓库。
- 现读本机原版的 states_panel.gui，添两处，写成 mod 里的 gui/states_panel.gui。那是原版的文件，不进仓库；游戏更新后重跑一遍。
"""
import re
from pathlib import Path

from hubu_ui_kit import T, bar, box, btn, cmp, gauge, head, img, ind, nine, pbar, sgui, txt

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/hubu_difang"
GAME = Path("D:/steam/steamapps/common/Victoria 3/game")
S = "State.MakeScope"
YEARS = 20
MINE = f"And(ObjectsEqual(State.GetCountry.Self, GetPlayer.Self), {S}.Var('hb_gv_ready').IsSet)"
# 本月进项、开支：键、文字、颜色、算式
IN = [("a", "HB_GI_A", (90, 155, 181), "var:hb_p_got"), ("b", "HB_GI_B", (217, 176, 106), "var:hb_pm_lijin_rev"), ("c", "HB_GI_C", (127, 181, 138), "{ value = var:hb_p_gain min = 0 }"),
      ("d", "HB_GI_D", (79, 127, 149), "{ value = var:hb_pm_aid_in add = var:hb_pm_comp }"), ("e", "HB_GI_E", (143, 138, 124), "var:hb_p_sold")]
OUT = [("a", "HB_GO_A", (90, 155, 181), "var:hb_p_out"), ("b", "HB_GO_B", (181, 138, 196), "var:hb_p_paid"), ("c", "HB_GO_C", (200, 100, 79), "{ value = var:hb_p_act min = 0 }"),
       ("d", "HB_GO_D", (79, 127, 149), "{ value = var:hb_pm_aid_out add = var:hb_pm_relief }"), ("e", "HB_GO_E", (143, 138, 124), "{ value = var:hb_pm_remit add = var:hb_pm_save add = { value = var:hb_p_gain multiply = -1 min = 0 } }")]
WORD = {"loy": ("离心", "疏远", "观望", "听话", "贴心"), "pow": ("孱弱", "单薄", "中等", "雄厚", "坐大"), "graft": ("清廉", "小贪", "中等", "大贪", "糜烂")}


def write(rel: str, text: str) -> None:
    p = MOD / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\ufeff" + text.strip("\n") + "\n", encoding="utf-8", newline="\n")


def patch() -> str:
    t = (GAME / "gui/states_panel.gui").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    for old, new in (
        ('\t\tblockoverride "highlight_name" {\n\t\t\tname = "tutorial_highlight_second_header"',
         None),
        ("\t\t\t\tstate_panel_modifiers_content = {\n", "\t\t\t\thb_state_gov = {}\n\n\t\t\t\tstate_panel_modifiers_content = {\n"),
    ):
        if t.count(old) != 1:
            raise SystemExit("原版地区面板变了样，认不出这一处：" + old.strip()[:60])
        if new:
            t = t.replace(old, new)
        else:  # 原版页签条只有五格。自己的省换成六格的，别人的照旧
            i = t.index(old)
            j = t.rindex("\t\t\ttab_buttons = {\n", 0, i)
            t = t[:j] + f"\t\t\thb_state_tab = {{}}\n\t\t\ttab_buttons = {{\n\t\t\t\tvisible = \"[Not({MINE})]\"\n" + t[j + len("\t\t\ttab_buttons = {\n"):]
    # “征税能力”旁的加号：有衙门的省扩衙门
    a = "State.GetBuilding('building_government_administration')"
    if t.count(a) != 1:
        raise SystemExit("原版地区面板变了样，认不出征税能力旁的加号")
    i = t.index(a)
    i, e = [m.start() for m in re.finditer(r"^\t{5}\w+ = \{$", t[:i], re.M)][-1], t.index("\n\t\t\t\t\t}\n", i) + len("\n\t\t\t\t\t}\n")
    return t[:e] + t[i:e].replace("building_government_administration", "building_hb_admin") + t[e:]


def V(n, f="0") -> str:
    return f"[{S}.Var('{n}').GetValue|{f}]"


def NV(n, s=S) -> str:
    return f'"[FixedPointToFloat({s}.Var(\'{n}\').GetValue)]"'


C = lambda op, v, n: cmp(op, v, n, S)
VAC = f"{S}.Var('hb_p_vac').IsSet"


def ab(x, y, w, sg, text, tip, vis="", **kw) -> str:
    ok, act = sgui(sg, S)
    return btn(x, y, w, 36, text, tip, act, ok=ok, vis=vis, size=15, **kw)


def governor() -> str:
    face = f"""widget = {{
	visible = "[And({S}.Var('hb_p_man').IsSet, Not({VAC}))]"
	datacontext = "[{S}.Var('hb_p_man').GetCharacter]"
	size = {{ 217 261 }}
	position = {{ 2 6 }}
	character_portrait_large_torso = {{ blockoverride "show_hat" {{}} }}
}}
"""
    face += f'widget = {{ visible = "[{VAC}]" position = {{ 4 20 }} size = {{ 208 236 }}\n' + ind(nine(0, 0, 208, 236, "pit", 4) + txt(0, 0, 208, 236, "HB_GV_VAC", "hcenter", size=22, alpha=0.6)) + "}\n"
    x = 232
    s = face + txt(x, 10, 300, 38, "[State.GetCustom('hb_v_p_name')]", fmt="#header", size=27, visible=f'"[And(Not({VAC}), GetPlayer.MakeScope.Var(\'hb_ms_on\').IsSet)]"') + txt(x, 10, 300, 38, f"[{S}.Var('hb_p_man').GetCharacter.GetFullNameNoFormatting]", fmt="#header", size=27, elide="right", fontsize_min=16, visible=f"\"[And(And(Not({VAC}), Not(GetPlayer.MakeScope.Var('hb_ms_on').IsSet)), {S}.Var('hb_p_man').IsSet)]\"") + txt(x, 10, 300, 38, "HB_GV_VAC2", fmt="#header", size=27, visible=f'"[{VAC}]"')
    s += txt(x, 46, 300, 22, "[State.GetCustom('hb_v_p_type')]", size=14, alpha=0.7, visible=f'"[Not({VAC})]"') + txt(x, 46, 300, 22, "HB_UP_VAC", size=14, alpha=0.7, visible=f'"[{VAC}]"', elide="right")
    y = 76
    for k, b, live in (("FROM", f"[{S}.Var('hb_p_ig').GetInterestGroup.GetNameNoFormatting]", 1), ("MIND", "[State.GetCustom('hb_uv_creed')]", 1), ("TERM", "HB_GV_TERM_V", 1), ("FAME", "HB_GV_FAME_V", 1), ("DID", "[State.GetCustom('hb_v_p_did')]", 1),
                       ("LOY", V("hb_p_loy") + "　[State.GetCustom('hb_uv5_loy')]", 0), ("POW", V("hb_p_pow") + "　[State.GetCustom('hb_uv5_pow')]", 0), ("GRAFT", V("hb_p_graft") + "　[State.GetCustom('hb_uv5_graft')]", 0)):
        kw = {"visible": f'"[Not({VAC})]"'} if live else {}
        v = txt(48, 0, 252, 23, b, size=15, elide="right", fontsize_min=11, **kw)
        if "GetCustom('hb_uv5" in b:
            v = v.replace(' text = "', ' raw_text = "', 1)
        s += box(x, y, 304, 23, txt(0, 0, 46, 23, f"HB_GV_F_{k}", size=14, alpha=0.65, **kw) + v, "HB_UP_GOV_TT" if k in ("LOY", "POW", "GRAFT") else "HB_UP_DID_TT" if k == "DID" else "")
        y += 24
    return "widget = {\n\tsize = { 540 276 }\n" + ind(s) + "}\n"


def pick() -> str:
    """出缺时点人：三张牌。"""
    s = ""
    for n in (1, 2, 3):
        ok, act = sgui(f"hb_ui_p_pick_{n}", S)
        c = nine(0, 0, 174, 196, "pit", 4) + f'icon = {{ position = {{ 10 10 }} size = {{ 38 38 }} texture = "[{S}.Var(\'hb_p_c{n}_ig\').GetInterestGroup.GetTexture]" }}\n'
        c += txt(54, 8, 114, 24, f"[State.GetCustom('hb_v_p_c{n}_name')]", fmt="#variable") + txt(54, 30, 114, 20, f"[{S}.Var('hb_p_c{n}_ig').GetInterestGroup.GetNameNoFormatting]", size=13, alpha=0.7, elide="right")
        for y, h, k in ((56, 52, f"hb_v_p_c{n}_type"), (108, 44, f"hb_uv_creed_c{n}")):
            c += f'textbox = {{ position = {{ 10 {y} }} size = {{ 154 {h} }} align = left|top|nobaseline multiline = yes fontsize = 14 fontsize_min = 11 text = "[State.GetCustom(\'{k}\')]" }}\n'
        c += btn(10, 154, 154, 34, "HB_UP_PICK", f"HB_UI_P_PICK_{n}_TT", act, ok=ok, kind="go")
        s += box((n - 1) * 183, 0, 174, 196, c, vis=f"{S}.Var('hb_p_c{n}_ig').IsSet")
    return f'widget = {{\n\tvisible = "[{VAC}]"\n\tsize = {{ 540 206 }}\n' + ind(s) + "}\n"


def gauges() -> str:
    s = ""
    for i, (k, u, v) in enumerate((("LIQ", "liq", "hb_pm_liq"), ("BIZ", "biz", "hb_pm_biz"), ("LAND", "land", "hb_pm_land"), ("MOOD", "mood", "hb_pm_mood"))):
        g = txt(0, 0, 44, 26, f"HB_PM_{k}", size=15) + txt(46, 0, 22, 26, f"HB_UP_{k}_LO", "hcenter", size=13, alpha=0.7) + gauge(74, 3, 320, NV(v), rev=k == "MOOD") + txt(402, 0, 22, 26, f"HB_UP_{k}_HI", "hcenter", size=13, alpha=0.7)
        g += txt(424, 0, 46, 26, V(v), "right", "#variable", 16) + txt(478, 0, 60, 26, f"[State.GetCustom('hb_uv_{u}')]", size=15, alpha=0.75)
        s += box(0, 27 * i, 540, 26, g, f"HB_UP_G_{k}_TT")
    return "widget = {\n\tsize = { 540 122 }\n" + ind(s) + "}\n"


def vow() -> str:
    """主张：许了什么、办到几成、期限走到哪。"""
    out = ""
    for n in (1, 2):
        k = f"hb_vw{n}_"
        live = C("eq", k + "st", 0)
        s = img(0, 0, 540, 1, "rule") + txt(0, 6, 380, 28, f"[State.GetCustom('hb_v_vw{n}')]", fmt="#header", size=17) + txt(380, 6, 160, 28, f"[State.GetCustom('hb_v_vww{n}')]", "right", size=15)
        s += txt(0, 33, 540, 22, f"[State.GetCustom('hb_v_vwd{n}')]", size=14, alpha=0.75, elide="right", fontsize_min=11)
        s += pbar(0, 59, 540, 16, NV(k + "p"), "seg_gold", 100)
        s += f'widget = {{ visible = "[{live}]" position = {{ 0 57 }} size = {{ 540 20 }} alwaystransparent = yes\n' + ind(bar(0, 0, 540, 20, NV(k + "q"), "clear", marker=f'icon = {{ size = {{ 2 20 }} widgetanchor = hcenter parentanchor = vcenter texture = "{T}white.dds" }}')) + "}\n"
        row = ab(0, 6, 120, f"hb_ui_vw_help_{n}", f"HB_VW_HELP_{n}", f"HB_VW_HELP_TT_{n}") + ab(126, 6, 96, f"hb_ui_vw_off_{n}", f"HB_VW_OFF_{n}", "HB_VW_OFF_TT")
        out += f'flowcontainer = {{\n\tvisible = "[And({S}.Var(\'{k}k\').IsSet, {C("gt", k + "k", 0)})]"\n\tdirection = vertical\n\tignoreinvisible = yes\n\tmargin_bottom = 8\n\tusing = tooltip_ne\n\ttooltip = "HB_VW_TT_{n}"\n' + ind("widget = {\n\tsize = { 540 78 }\n" + ind(s) + "}\n" + f'widget = {{ visible = "[{live}]" size = {{ 540 44 }}\n' + ind(row) + "}\n") + "}\n"
    return f"flowcontainer = {{\n\tvisible = \"[And({S}.Var('hb_vw1_k').IsSet, And({C('gt', 'hb_vw1_k', 0)}, Not({VAC})))]\"\n\tdirection = vertical\n\tignoreinvisible = yes\n" + ind(head("HB_VW_H", right=txt(240, 0, 288, 36, "HB_VW_H2", "right", size=14, alpha=0.8)) + out) + "}\n"


def pies() -> str:
    s = ""
    for x, side, rows in ((0, "i", IN), (276, "o", OUT)):
        s += txt(x, 6, 110, 26, "HB_GV_IN" if side == "i" else "HB_GV_OUT", size=16) + txt(x + 110, 6, 154, 26, "@money!" + V(f"hb_g{side}_sum", "D"), "right", "#variable", 16)
        p = "".join(f'progresspie = {{ size = {{ 100 100 }} alwaystransparent = yes texture = "gfx/interface/icons/hb_pie/{side}{k}_pie.dds" framesize = {{ 128 128 }} frame = 2 min = 0 max = 1 value = {NV(f"hb_g{side}_s_{k}")} }}\n' for k, *_ in reversed(rows))
        s += box(x, 44, 100, 100, img(0, 0, 100, 100, "gfx/interface/icons/hb_pie/none.dds") + p)
        for i, (k, n, *_) in enumerate(rows):
            s += box(x + 108, 38 + 23 * i, 156, 22, img(0, 6, 11, 11, f"gfx/interface/icons/hb_pie/{side}{k}.dds") + txt(17, 0, 72, 22, n, size=14, fontsize_min=10) + txt(84, 0, 72, 22, "@money!" + V(f"hb_g{side}_v_{k}", "D"), "right", size=14, fontsize_min=10), n + "_TT")
    return "widget = {\n\tsize = { 540 162 }\n" + ind(s) + "}\n"


def hist() -> str:
    tab = lambda k: f"GetVariableSystem.HasValue('hb_gv_h', '{k}')"
    first = f"Not(Or({tab('d')}, {tab('l')}))"
    sw = "".join(btn(330 + 70 * i, 4, 64, 28, f"HB_GV_HT_{i}", "", f"GetVariableSystem.Set('hb_gv_h', '{k}')", on=on, size=14) for i, (k, on) in enumerate((("io", first), ("d", tab("d")), ("l", tab("l")))))
    s = img(0, 156, 540, 1, "rule")
    col = lambda i, v, x, w, c, mx: bar(x, 34, w, 122, NV(f"hb_gh_{v}_{i}"), c, NV(mx) if isinstance(mx, str) else mx, way="vertical")
    for on, parts, mx in ((first, (("i", 1, 11, "blue_flat"), ("o", 13, 11, "orange")), "hb_gh_max"), (tab("d"), (("d", 3, 19, "rust"),), "hb_gh_dmax"), (tab("l"), (("l", 3, 19, "gold_flat"),), 100)):
        g = ""
        for i in range(YEARS, 0, -1):
            g += box((YEARS - i) * 27, 0, 26, 156, "".join(col(i, v, x, w, c, mx) for v, x, w, c in parts), f"HB_GV_H_{i}")
        top = {"hb_gh_max": "最高 @money!" + V("hb_gh_max", "D"), "hb_gh_dmax": "最高 @money!" + V("hb_gh_dmax", "D")}.get(mx, "满 100")
        g += txt(0, 6, 220, 22, top, size=13, alpha=0.7)
        if mx == "hb_gh_max":
            g += img(400, 11, 11, 11, "blue_flat") + txt(416, 6, 50, 22, "HB_GV_IN", size=13) + img(472, 11, 11, 11, "orange") + txt(488, 6, 50, 22, "HB_GV_OUT", size=13)
        s += f'widget = {{ visible = "[{on}]" size = {{ 540 156 }}\n' + ind(g) + "}\n"
    s += txt(0, 158, 100, 20, "HB_GV_AGO", size=13, alpha=0.7) + txt(440, 158, 100, 20, "HB_GV_LAST", "right", size=13, alpha=0.7)
    return head("HB_GV_H_HIST", right=sw) + "widget = {\n\tsize = { 540 186 }\n" + ind(s) + "}\n"


def orders() -> str:
    pos = lambda v: f"And({S}.Var('{v}').IsSet, {C('gt', v, 0)})"
    L = [("hb_ui_pm_rescue", "HB_ACT_PM_RESCUE", pos("hb_pm_run"))] + [(f"hb_ui_p_{k}", f"HB_P_{k.upper()}", "") for k in ("transfer", "audit", "clean", "subsidy", "bailout", "seize", "militia", "disband")]
    L += [("hb_ui_pm_aid_from", "HB_ACT_PM_AID_FROM", ""), ("hb_ui_pm_aid_to", "HB_ACT_PM_AID_TO", "GetPlayer.MakeScope.Var('hb_pm_pick').IsSet"), ("hb_ui_pm_aid_stop", "HB_ACT_PM_AID_STOP", f"Or({S}.Var('hb_pm_to').IsSet, {S}.Var('hb_pm_from').IsSet)"),
          ("hb_ui_pm_lijin_cut", "HB_ACT_PM_LIJIN_CUT", pos("hb_pm_lijin")), ("hb_ui_p_veto", "HB_P_VETO", cmp("eq", "hb_p_sys", 2))]
    return head("HB_UP_H_ACT", right=txt(300, 0, 228, 36, "HB_GV_CASH", "right", size=14)) + grid(L)


def grid(L) -> str:
    """常在的九个排成三行，看情形才有的另排一行。"""
    fix = [x for x in L if not x[2]]
    may = [x for x in L if x[2]]
    s = "".join(ab((i % 3) * 183, 6 + (i // 3) * 42, 174, g, t, g.upper() + "_TT") for i, (g, t, _) in enumerate(fix))
    ok, act = sgui("hb_ui_p_auto")
    m = f'widget = {{ visible = "[{cmp("eq", "hb_p_sys", 1)}]" size = {{ 132 38 }}\n' + ind(btn(0, 0, 130, 36, "HB_P_AUTO", "HB_UI_P_AUTO_TT", act, ok=ok, on=cmp("gt", "hb_p_auto", 0), size=15)) + "}\n"
    m += "".join(f'widget = {{ visible = "[{v}]" size = {{ 132 38 }}\n' + ind(ab(0, 0, 130, g, t, g.upper() + "_TT")) + "}\n" for g, t, v in may)
    return f"widget = {{\n\tsize = {{ 540 {6 + 42 * ((len(fix) + 2) // 3)} }}\n" + ind(s) + "}\n" + "flowcontainer = {\n\tignoreinvisible = yes\n\tspacing = 4\n" + ind(m) + "}\n"


def tabs() -> str:
    """原版页签条只有五格，照它的零件拼一条六格的。"""
    edge = 'icon = { texture = "gfx/interface/tabs/tab_divider.dds" layoutpolicy_horizontal = fixed layoutpolicy_vertical = expanding size = { 5 -1 } spriteType = Corneredstretched spriteborder = { 0 20 } }\n'
    lay = "layoutstretchfactor_horizontal = 1 layoutpolicy_horizontal = preferred"
    s = edge
    for i, (k, n) in enumerate((("default", "OVERVIEW"), ("buildings", "BUILDINGS"), ("population", "POPULATION"), ("local_goods", "LOCAL_PRICES"), ("modifiers", "INFORMATION"), ("hubu", "HB_GV_TAB"))):
        on = f"InformationPanel.IsTabSelected('{k}')"
        lab = lambda f: f'textbox = {{ text = "{n}" default_format = "{f}" using = tab_text_properties }}'
        name = {"default": "state_overview", "buildings": "building_tab", "population": "state_population_tab"}.get(k)
        nm = f'name = "tutorial_highlight_{name}" ' if name else ""
        more = " onclick = \"[GetVariableSystem.Set('population_subtab', 'statistics')]\"" if k == "population" else ""
        key = f' input_action = "tab_{i + 1}"' if i < 5 else ""
        s += f'tab_button = {{ {nm}{lay} visible = "[Not({on})]"{key} using = tooltip_above tooltip = "{"HB_GV_TAB_TT" if k == "hubu" else n}" onclick = "[InformationPanel.SelectTab(\'{k}\')]"{more} {lab("#title")} }}\n'
        s += f'icon = {{ using = selected_tabs {lay} visible = "[{on}]" {lab("#variable")} }}\n'
    return s + edge


def gui() -> str:
    body = head("HB_UP_H_GOV", right=txt(300, 0, 228, 36, "[TimeKeeper.GetCurrentDate.Format('y年 m月 d日')]", "right", size=15)) + governor() + pick() + gauges() + vow()
    body += head("HB_GV_H_PIE", right=txt(200, 0, 160, 36, "HB_GV_PURSE", "right", size=15) + txt(364, 0, 164, 36, "HB_GV_DEBT", "right", size=15)) + pies() + hist() + orders()
    return f"""# 省政页：由 tools/hubu_state_tab.py 生成，勿手改。嵌在原版地区面板里
types hubu_gov_types
{{
	type hb_state_tab = hbox {{
		visible = "[{MINE}]"
		margin = {{ 3 0 }}
		layoutpolicy_horizontal = expanding
		layoutpolicy_vertical = fixed
{ind(tabs(), 2)}	}}
	type hb_state_gov = flowcontainer {{
		visible = "[And(InformationPanel.IsTabSelected('hubu'), {MINE})]"
		direction = vertical
		ignoreinvisible = yes
		parentanchor = hcenter
		spacing = 4
		margin_bottom = 60
{ind(body, 2)}	}}
}}"""


def effects() -> str:
    def side(p, rows):
        s = "".join(f"\tset_variable = {{ name = hb_g{p}_v_{k} value = {e} }}\n" for k, _, _, e in rows)
        s += f"\tset_variable = {{ name = hb_g{p}_sum value = {{ value = 0 {' '.join(f'add = var:hb_g{p}_v_{k}' for k, *_ in rows)} }} }}\n"
        cum = ""
        for k, *_ in rows:
            cum += f" add = var:hb_g{p}_v_{k}"
            s += f"\tset_variable = {{ name = hb_g{p}_s_{k} value = {{ value = 0{cum} divide = {{ value = var:hb_g{p}_sum min = 1 }} }} }}\n"
        return s
    month = side("i", IN) + side("o", OUT)
    shift = "".join(f"\tset_variable = {{ name = hb_gh_{v}_{i} value = var:hb_gh_{v}_{i - 1} }}\n" for i in range(YEARS, 1, -1) for v in "iodl")
    h0 = "".join(f"\tset_variable = {{ name = hb_gh_{v}_{i} value = 0 }}\n" for i in range(1, YEARS + 1) for v in "iodl")
    mx = " ".join(f"min = var:hb_gh_{v}_{i}" for i in range(1, YEARS + 1) for v in "io")
    dx = " ".join(f"min = var:hb_gh_d_{i}" for i in range(1, YEARS + 1))
    return f"""
# 省政页的账与人：由 tools/hubu_state_tab.py 生成，勿手改。每月入口 hb_gv_month（country scope），在 hb_prov 之后，只给玩家记
# 省：hb_gi_v_* hb_go_v_* 本月各项进、出  _s_* 饼图累计比例  hb_gv_in hb_gv_out 今年累计  hb_gh_i_ o_ d_ l_N 前 N 年收、支、省债、向心  hb_p_man 督抚本人
# 国：hb_ms_on 是大清，督抚用自家名册上的中文名
hb_gv_month = {{
	if = {{
		limit = {{ OR = {{ is_ai = no has_global_variable = hb_debug }} }}
		save_temporary_scope_as = hb_pc
		if = {{
			limit = {{ NOT = {{ has_variable = hb_gv_m }} }}
			set_variable = {{ name = hb_gv_m value = 0 }}
		}}
		change_variable = {{ name = hb_gv_m add = 1 }}
		every_scope_state = {{
			limit = {{ is_incorporated = yes has_variable = hb_p_loy has_variable = hb_pm_aid_out }}
			hb_gv_one = yes
		}}
		if = {{
			limit = {{ var:hb_gv_m >= 12 }}
			set_variable = {{ name = hb_gv_m value = 0 }}
		}}
		if = {{
			limit = {{ exists = c:CHI this = c:CHI NOT = {{ has_variable = hb_ms_on }} }}
			set_variable = hb_ms_on
		}}
	}}
}}
hb_gv_new = {{
	set_variable = hb_gv_ready
	set_variable = {{ name = hb_gv_in value = 0 }}
	set_variable = {{ name = hb_gh_max value = 1 }}
	set_variable = {{ name = hb_gv_out value = 0 }}
	set_variable = {{ name = hb_gh_dmax value = 1 }}
{h0}}}
hb_gv_one = {{
	if = {{
		limit = {{ NOT = {{ has_variable = hb_gv_ready }} }}
		hb_gv_new = yes
	}}
	change_variable = {{ name = hb_gv_in add = {{ value = var:hb_p_got add = var:hb_p_sold add = {{ value = var:hb_p_gain min = 0 }} add = var:hb_pm_lijin_rev add = var:hb_pm_aid_in add = var:hb_pm_comp }} }}
{month}	change_variable = {{ name = hb_gv_out add = var:hb_go_sum }}
	if = {{
		limit = {{ scope:hb_pc = {{ var:hb_gv_m >= 12 }} }}
		hb_gv_close = yes
	}}
	hb_gv_man = yes
}}
hb_gv_close = {{	# 年终结账
{shift}	set_variable = {{ name = hb_gh_i_1 value = var:hb_gv_in }}
	set_variable = {{ name = hb_gh_o_1 value = var:hb_gv_out }}
	set_variable = {{ name = hb_gh_d_1 value = var:hb_p_debt }}
	set_variable = {{ name = hb_gh_l_1 value = var:hb_p_loy }}
	set_variable = {{ name = hb_gv_out value = 0 }}
	set_variable = {{ name = hb_gh_dmax value = {{ value = 1 {dx} }} }}
	set_variable = {{ name = hb_gv_in value = 0 }}
	set_variable = {{ name = hb_gh_max value = {{ value = 1 {mx} }} }}
}}
# 督抚要有真人：换了人就另造一位，旧的退下
hb_gv_man = {{
	if = {{
		limit = {{
			has_variable = hb_p_ig
			exists = var:hb_p_ig
			OR = {{
				NOT = {{ has_variable = hb_p_man }}
				NOT = {{ exists = var:hb_p_man }}
				NOT = {{ has_variable = hb_p_man_nm }}
				NOT = {{ var:hb_p_man_nm = var:hb_p_name }}
			}}
		}}
		if = {{
			limit = {{ has_variable = hb_p_man exists = var:hb_p_man }}
			var:hb_p_man = {{ retire_character = {{ hidden = yes value = yes }} }}
		}}
		save_temporary_scope_as = hb_gs
		var:hb_p_ig = {{ save_temporary_scope_as = hb_gig }}
		scope:hb_pc = {{
			create_character = {{
				interest_group = scope:hb_gig
				age = {{ 42 62 }}
				save_scope_as = hb_gman
			}}
		}}
		set_variable = {{ name = hb_p_man value = scope:hb_gman }}
		set_variable = {{ name = hb_p_man_nm value = var:hb_p_name }}
	}}
}}"""


def main() -> None:
    from PIL import Image, ImageDraw
    (MOD / "gui").mkdir(exist_ok=True)
    (MOD / "gui/states_panel.gui").write_text("\ufeff" + patch(), encoding="utf-8", newline="\n")
    write("gui/hubu_gov.gui", gui())
    write("common/scripted_effects/hb_gov.txt", effects())
    h = lambda k, i, f="D": f"[{S}.Var('hb_gh_{k}_{i}').GetValue|{f}]"
    loc = {"HB_GV_TAB": "省政", "HB_GV_TAB_TT": "督抚、省库、历年收支", "HB_GV_H_PIE": "本月收支", "HB_GV_H_HIST": "二十年来", "HB_GV_VAC": "出缺", "HB_GV_VAC2": "督抚出缺",
           "HB_GV_IN": "进项", "HB_GV_OUT": "开支", "HB_GV_HT_0": "收支", "HB_GV_HT_1": "省债", "HB_GV_HT_2": "向心", "HB_GV_AGO": "二十年前", "HB_GV_LAST": "去年",
           "HB_GV_PURSE": "省库 @money!" + V("hb_p_purse", "D"), "HB_GV_DEBT": "省债 @money!" + V("hb_p_debt", "D"), "HB_GV_CASH": "国库 @money![GetPlayer.GetGoldReserves|D]",
           "HB_GV_F_FROM": "出身", "HB_GV_F_MIND": "心向", "HB_GV_F_TERM": "任期", "HB_GV_F_FAME": "口碑", "HB_GV_F_DID": "近来", "HB_GV_F_LOY": "向心", "HB_GV_F_POW": "实力", "HB_GV_F_GRAFT": "贪墨",
           "HB_GV_TERM_V": "还剩 " + V("hb_p_term") + " 个月", "HB_GV_FAME_V": f"应过的办成 {V('hb_vw_ok')} 桩，食言 {V('hb_vw_no')} 桩",
           "HB_GI_A": "分得的税", "HB_GI_B": "厘金", "HB_GI_C": "官办厂利", "HB_GI_D": "协饷补贴", "HB_GI_E": "卖官地", "HB_GO_A": "衙门开支", "HB_GO_B": "还本付息", "HB_GO_C": "督抚自办", "HB_GO_D": "协饷赈济", "HB_GO_E": "其他",
           "HB_GI_A_TT": "$HB_UP_L_GOT_TT$", "HB_GI_B_TT": "$HB_UP_L_LIJIN_TT$", "HB_GI_C_TT": "$HB_UP_L_GAIN_TT$", "HB_GI_D_TT": f"别省接济 @money!{V('hb_pm_aid_in', 'D')}\\n国库补厘 @money!{V('hb_pm_comp', 'D')}", "HB_GI_E_TT": "$HB_UP_L_SOLD_TT$",
           "HB_GO_A_TT": "$HB_UP_L_SPEND_TT$", "HB_GO_B_TT": "$HB_UP_L_PAID_TT$", "HB_GO_C_TT": "$HB_UP_L_ACT_TT$", "HB_GO_D_TT": f"接济别省 @money!{V('hb_pm_aid_out', 'D')}\\n赈济 @money!{V('hb_pm_relief', 'D')}",
           "HB_GO_E_TT": f"缓征 @money!{V('hb_pm_remit', 'D')}\\n救钱庄 @money!{V('hb_pm_save', 'D')}\\n厂子亏空 @money![Max_CFixedPoint('(CFixedPoint)0', Negate_CFixedPoint({S}.Var('hb_p_gain').GetValue))|D]",
           }
    loc |= {f"HB_UV5_{k}_{i}": w for k, ws in WORD.items() for i, w in enumerate(ws)}
    loc |= {f"HB_GV_H_{i}": f"{i} 年前\\n收 @money!{h('i', i)}\\n支 @money!{h('o', i)}\\n省债 @money!{h('d', i)}\\n向心 {h('l', i, '0')}" for i in range(1, YEARS + 1)}
    write("common/customizable_localization/hb_gov.txt", "# 由 tools/hubu_state_tab.py 生成\n" + "".join(
        f"hb_uv5_{k} = {{\n\ttype = state\n" + "".join(f"\ttext = {{ trigger = {{ has_variable = hb_p_{k} var:hb_p_{k} >= {20 * i} }} localization_key = HB_UV5_{k}_{i} }}\n" for i in (4, 3, 2, 1)) + f"\ttext = {{ localization_key = HB_UV5_{k}_0 fallback = yes }}\n}}\n" for k in WORD))
    write("localization/simp_chinese/hb_gov_l_simp_chinese.yml", "l_simp_chinese:\n" + "".join(f' {k}: "{v}"\n' for k, v in loc.items()))
    out = MOD / "gfx/interface/icons/hb_pie"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.dds"):
        old.unlink()
    save = lambda im, n: im.save(out / f"{n}.dds")
    disk = lambda c: (lambda im: (ImageDraw.Draw(im).ellipse((6, 6, 505, 505), fill=c + (255,), outline=(23, 27, 29, 255), width=7), im.resize((128, 128), Image.LANCZOS))[1])(Image.new("RGBA", (512, 512), c + (0,)))
    save(disk((35, 40, 42)), "none")
    for p, rows in (("i", IN), ("o", OUT)):
        for k, _, c, _ in rows:
            save(Image.new("RGBA", (16, 16), c + (255,)), p + k)
            two = Image.new("RGBA", (256, 128), c + (0,))  # 左格空底，右格上色
            two.paste(disk(c), (128, 0))
            save(two, f"{p}{k}_pie")


if __name__ == "__main__":
    main()
