"""督抚衙门办厂：完工时把厂直接挂在衙门名下。

用法：python -X utf8 tools/hubu_yamen_gen.py
引擎要求业主所在地区写死州名，所以每样厂对每个州各写一段。只写 1836 年大清的各州，别处的官办厂仍记国有。
"""
import re
from pathlib import Path

from hubu_history import VANILLA_ADMIN, DELTAS, DIKES, LOWLANDS, PEOPLE_PER_LEVEL, RIVER_TRAITS, RIVERS, SEATS, dike_level, seat_level
from hubu_ui_kit import SLOPES, T, bar, box, cmp, img, ind, line, nine, pbar, rnd as round_btn, sgui, stack, txt

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/hubu_difang"
GAME = Path("D:/steam/steamapps/common/Victoria 3/game")


def write(rel: str, text: str) -> None:
    (MOD / rel).write_text("\ufeff" + text.strip("\n") + "\n", encoding="utf-8", newline="\n")


B = "Building.AccessState.MakeScope"
GI = "gfx/interface/icons/generic_icons/"
BI = "gfx/interface/buttons/button_icons/"


def acts() -> str:
    """面板上半截：衙门有督抚立绘、圆按钮、工资留成两块牌子、省库省债两条；河工局有堤况走势、圆按钮、堤况条。"""
    v = lambda n, f="0": f"[{B}.Var('{n}').GetValue|{f}]"
    fl = lambda n: f'"[FixedPointToFloat({B}.Var(\'{n}\').GetValue)]"'
    is_ = lambda b: f"ObjectsEqual(Building.GetBuildingType, GetBuildingType('{b}').Self)"
    mine = "ObjectsEqual(Building.AccessState.GetCountry.Self, GetPlayer.Self)"
    has = lambda n: f"{B}.Var('{n}').IsSet"
    own = cmp("eq", "hb_rv_own", 1, B)

    def rnd(x, y, icon, sg, tip, vis="", act="", s=35) -> str:
        ok, go = sgui(sg, B) if sg else ("", act)
        return round_btn(x, y, s, icon, tip, go, ok, vis)

    def pmt(x, y, icons, corner, tip, act, ok="") -> str:
        s = f'button = {{ size = {{ 66 66 }} using = expand_button_bg_dropdown using = tooltip_ne tooltip = "{tip}"{f" enabled = {chr(34)}[{ok}]{chr(34)}" if ok else ""} onclick = "[{act}]" }}\n'
        s += "".join(img(8, 8, 50, 50, i, alwaystransparent="yes", **({"visible": f'"[{c}]"'} if c else {})) for i, c in icons)
        s += f'textbox = {{ parentanchor = top|right position = {{ -5 0 }} autoresize = yes align = right|nobaseline using = fontsize_small default_format = "#P" {"text" if corner.startswith("[Sel") else "raw_text"} = "{corner}" background = {{ using = default_background margin = {{ 8 4 }} }} }}\n'
        return box(x, y, 66, 66, s)

    def wrap(name, vis, w, h, body) -> str:
        return f'\ttype {name} = widget {{\n\t\tvisible = "[{vis}]"\n\t\tsize = {{ {w} {h} }}\n\t\t{"" if w < 540 else "parentanchor = hcenter"}\n' + ind(body, 2) + "\t}\n"
    cn = "GetPlayer.MakeScope.Var('hb_ms_on').IsSet"  # 大清的督抚用自己起的名字，别国用人物本名
    name = txt(12, 10, 236, 28, "HB_YH_MAN", elide="right", visible=f'"[{cn}]"') + txt(12, 10, 236, 28, "HB_YH_MAN_W", elide="right", visible=f'"[And(Not({cn}), {has("hb_p_man")})]"')
    lines = name + "".join(txt(12, 10 + 30 * i, 220, 28, k) for i, k in ((1, "HB_YH_LOY"), (2, "HB_YH_POW"), (3, "HB_YH_TAX")))
    face = nine(250, 4, 166, 120, "pit", 4) + f"""widget = {{
	visible = "[{has("hb_p_man")}]"
	datacontext = "[{B}.Var('hb_p_man').GetCharacter]"
	position = {{ 252 6 }}
	size = {{ 162 116 }}
	scissor = yes
	character_portrait_base = {{ position = {{ 15 0 }} size = {{ 132 116 }} blockoverride "portrait_size" {{ size = {{ 132 145 }} }} blockoverride "portrait_position" {{ position = {{ 0 14 }} }} }}
}}
"""
    out = wrap("hb_yamen_head", f'And({is_("building_hb_admin")}, And({mine}, {has("hb_p_loy")}))', 425, 130, lines + face)
    st = "InformationPanelBar.OpenStatePanelTab(Building.AccessState, 'hubu')"
    ok, act = sgui("hb_ui_ym_pay", B)
    hi = cmp("eq", "hb_ym_pay", 1, B)
    s = rnd(4, 4, BI + "search.dds", "hb_ui_p_audit", "HB_YA_AUDIT_TT2") + rnd(44, 4, BI + "reset.dds", "hb_ui_p_transfer", "HB_YA_MOVE_TT") + rnd(84, 4, GI + "money.dds", "hb_ui_p_subsidy", "HB_YA_AID_TT") + rnd(124, 4, GI + "state.dds", "", "HB_YA_GO_TT", act=st)
    s += "divider_clean = { position = { 4 48 } size = { 532 2 } }\n"
    s += pmt(4, 58, ((GI + "coin_icon_03.dds", f"Not({hi})"), (GI + "coin_icon_08.dds", hi)), "[SelectLocalization(%s, 'HB_YA_HI', 'HB_YA_LO')]" % hi, "HB_YA_PAY_TT", act, ok) + pmt(80, 58, ((GI + "coin_icon_11.dds", ""),), v("hb_p_keep") + "%", "HB_YA_KEEP_TT", st)
    for y, n, k, tex, f in ((62, "hb_p_purse", "HB_YA_PURSE", "seg_gold", "hb_yo_purf"), (96, "hb_p_debt", "HB_YA_DEBT", "seg_red", "hb_yo_debf")):
        s += box(296, y, 240, 26, pbar(0, 0, 240, 26, fl(f), tex) + txt(8, 0, 130, 26, "@money!" + v(n, "D"), fmt="#variable") + txt(130, 0, 102, 26, k, "right", alpha=0.8), "HB_YA_BAR_TT")
    out += wrap("hb_yamen_mid", f'And({is_("building_hb_admin")}, And({mine}, {has("hb_ym_pay")}))', 540, 136, s)

    chart = nine(250, 4, 166, 120, "entry", 4) + nine(254, 8, 158, 78, "graph")
    chart += line(264, 8, 138, 78, 23, lambda i: f"hb_rv_c{23 - i}", lambda i: f"hb_rv_s{23 - i}", "ln_white", B, vis=lambda i: cmp("gt", f"hb_rv_s{23 - i}", 0, B)) + txt(254, 90, 158, 30, "HB_YH_DIKE", "hcenter", size=16)
    lines = name + "".join(txt(12, 10 + 30 * i, 220, 28, k) for i, k in ((1, "HB_YH_LOY"), (2, "HB_YH_HOLD")))
    out += wrap("hb_river_head", f'And({is_("building_hb_river")}, And({mine}, {has("hb_rv_c1")}))', 425, 130, lines + chart)
    s = rnd(4, 4, GI + "repairing_no_bg.dds", "hb_ui_rv_big", "HB_RA_BIG_TT") + rnd(44, 4, BI + "search.dds", "hb_ui_p_audit", "HB_RA_AUDIT_TT") + rnd(84, 4, GI + "arrow_right.dds", "hb_ui_rv_down", "HB_RA_DOWN_TT2", f"Not({own})") + rnd(84, 4, GI + "arrow_left.dds", "hb_ui_rv_up", "HB_RA_UP_TT2", own)
    s += txt(150, 4, 386, 22, "HB_RA_OWN0", "right", visible=f'"[Not({own})]"') + txt(150, 4, 386, 22, "HB_RA_OWN1", "right", visible=f'"[{own}]"') + txt(150, 25, 386, 22, "HB_RA_BIGON", "right", alpha=0.8, visible=f'"[{has("hb_rv_big")}]"')
    s += "divider_clean = { position = { 4 48 } size = { 532 2 } }\n" + box(4, 58, 532, 31, stack(532, 31, [("hb_ro_repf", "seg_teal"), ("hb_ro_capf", "pit_flat")], B) + txt(12, 0, 100, 31, v("hb_rv_rep"), fmt="#variable") + txt(300, 0, 222, 31, "HB_RA_DIKE", "right"), "HB_RO_DIKE_TT")
    return out + wrap("hb_river_mid", f'And({is_("building_hb_river")}, And({mine}, {has("hb_ro_repf")}))', 540, 96, s)


def out_gui() -> str:
    """产出栏里的行：衙门进省库的钱、河工局的水利好处。数由脚本每月记在省上。"""
    v = lambda n, f: f"[Building.AccessState.MakeScope.Var('{n}').GetValue|{f}]"

    def row(var: str, key: str, right: str) -> str:
        return f"""		building_process_entry = {{
			tooltip = "{key}_TT"
			blockoverride "visible" {{ visible = "[Building.AccessState.MakeScope.Var('{var}').IsSet]" }}
			blockoverride "text" {{ text = "{key}" }}
			blockoverride "text_right" {{ raw_text = "{right}" }}
		}}
"""
    box = lambda name, b, rows: f"""	type {name} = flowcontainer {{
		visible = "[ObjectsEqual(Building.GetBuildingType, GetBuildingType('{b}').Self)]"
		direction = vertical
		parentanchor = hcenter
		spacing = 5
{rows}	}}
"""
    ym = "".join(row(n, k, "#variable @money!" + v(n, "K") + "#!") for n, k in (("hb_yo_div", "HB_YO_DIV"), ("hb_yo_got", "HB_YO_GOT"), ("hb_yo_lj", "HB_YO_LJ"), ("hb_yo_aid", "HB_YO_AID")))
    rv = row("hb_ro_irr", "HB_RO_IRR", v("hb_ro_irr", "+=1") + "%") + row("hb_ro_fld", "HB_RO_FLD", "#P " + v("hb_ro_fld", "1") + "%#!") + row("hb_ro_hold", "HB_RO_HOLD", "#variable " + v("hb_ro_hold", "1") + "#!")
    return "# 由 tools/hubu_yamen_gen.py 生成，勿手改\ntypes hubu_yamen_types\n{\n" + box("hb_yamen_out", "building_hb_admin", ym) + box("hb_river_out", "building_hb_river", rv) + acts() + "}"


def patch() -> str:
    t = (GAME / "gui/building_details_panel.gui").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    k = "\t\t\t\t\t### Subsistence output\n"
    if t.count(k) != 1:
        raise SystemExit("原版建筑面板变了样，认不出产出栏")
    # 头上那块：衙门换掉“排名、利润走势”，河工局原本空着
    a = "\t\t\t\t### PRODUCTIVITY\n\t\t\t\tflowcontainer = {\n\t\t\t\t\tdirection = vertical\n\t\t\t\t\tvisible = \"[And(Not(Building.IsGovernmentFunded), Not(Building.IsSubsistenceBuilding))]\"\n"
    b = "\t\t### BUILDING ASSETS\n"
    if t.count(a) != 1 or t.count(b) != 1:
        raise SystemExit("原版建筑面板变了样，认不出头上那块")
    ym = "And(ObjectsEqual(Building.GetBuildingType, GetBuildingType('building_hb_admin').Self), ObjectsEqual(Building.AccessState.GetCountry.Self, GetPlayer.Self))"
    t = t.replace(a, "\t\t\t\thb_yamen_head = {}\n\t\t\t\thb_river_head = {}\n\n" + a.replace("And(Not(Building.IsGov", f"And(Not({ym}), And(Not(Building.IsGov").replace("Building))]", "Building)))]"))
    t = t.replace(b, "\t\thb_yamen_mid = {}\n\t\thb_river_mid = {}\n\n" + b)
    return t.replace(k, "\t\t\t\t\thb_yamen_out = {}\n\t\t\t\t\thb_river_out = {}\n\n" + k)


def patch_list() -> str:
    """建造时的州列表：衙门同原版机构一样，列征税能力，不列盈利。"""
    t = (GAME / "gui/map_list_panel.gui").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    t, n = re.subn(r"ObjectsEqual\((\w+\.GetBuildingType), GetBuildingType\('building_government_administration'\)\.Self\)",
                   r"Or(ObjectsEqual(\1, GetBuildingType('building_government_administration').Self), ObjectsEqual(\1, GetBuildingType('building_hb_admin').Self))", t)
    if n != 6:
        raise SystemExit(f"原版州列表变了样，征税能力该有 6 处，见到 {n} 处")
    return t


def history() -> str:
    """开局直接摆衙门、撤掉原版机构，省得头几个月没人办差。"""
    pm = "pm_hb_ym_2 pm_professional_bureaucrats pm_religious_bureaucrats"
    rows = "".join(f"""	s:STATE_{k} = {{
		region_state:CHI = {{
{'			remove_building = building_government_administration' + chr(10) if k in VANILLA_ADMIN else ''}			create_building = {{
				building = "building_hb_admin"
				level = {seat_level(n, k)}
				reserves = 1
				activate_production_methods = {{ {pm} }}
			}}
			create_building = {{ building = "building_hb_yamen" level = 1 reserves = 1 }}
		}}
	}}
""" for k, (n, _) in SEATS.items())
    return "# 由 tools/hubu_yamen_gen.py 生成，勿手改。排在原版 11_east_asia 之后\nBUILDINGS = {\n" + rows + "}"


def main() -> None:
    t = (GAME / "common/history/states/00_states.txt").read_text(encoding="utf-8-sig")
    st = [m[1] for m in re.finditer(r"\ts:(STATE_\w+)\s*=\s*\{(.*?)\n\t\}", t, re.S) if "country = c:CHI" in m[2]]
    prov = (MOD / "common/scripted_effects/hb_prov.txt").read_text(encoding="utf-8-sig")
    jobs = [(b, int(n)) for b, n in re.findall(r"hb_p_try = \{ T = (\w+) N = (\d+) \}", prov) if b != "university"]
    done = "".join(f"\tif = {{\n\t\tlimit = {{ var:hb_ym_job = {n} }}\n\t\thb_ym_make = {{ T = {b} }}\n\t}}\n" for b, n in jobs)
    make = "".join(f"\t{'if' if i == 0 else 'else_if'} = {{\n\t\tlimit = {{ state_region = s:{s} }}\n\t\thb_ym_put = {{ T = $T$ R = {s} }}\n\t}}\n" for i, s in enumerate(st))
    steps = "".join(f"\thb_ym_step = {{ T = $T$ R = $R$ L = {n} }}\n" for n in range(1, 11))
    hist = "".join(f"\t\tif = {{\n\t\t\tlimit = {{ has_variable = hb_rv_h{i - 1} }}\n\t\t\tset_variable = {{ name = hb_rv_h{i} value = var:hb_rv_h{i - 1} }}\n\t\t}}\n" for i in range(24, 1, -1)) + "\t\tset_variable = { name = hb_rv_h1 value = var:hb_rv_rep }\n"
    hist += "".join(f"\t\tset_variable = {{ name = hb_rv_s{i} value = 0 }}\n\t\tset_variable = {{ name = hb_rv_c{i} value = 0 }}\n\t\tif = {{\n\t\t\tlimit = {{ has_variable = hb_rv_h{i + 1} }}\n\t\t\tset_variable = {{ name = hb_rv_c{i} value = {{ value = var:hb_rv_h{i} add = var:hb_rv_h{i + 1} divide = 200 }} }}\n"
                    f"\t\t\tset_variable = {{ name = hb_rv_s{i} value = {{ value = var:hb_rv_h{i} subtract = var:hb_rv_h{i + 1} multiply = {SLOPES / 100} add = {SLOPES + 1} round = yes min = 1 max = {2 * SLOPES + 1} }} }}\n\t\t}}\n" for i in range(1, 24))
    sizes = "".join(f"\t\tif = {{\n\t\t\tlimit = {{ state_region = s:STATE_{k} }}\n\t\t\tset_variable = {{ name = hb_ym_lv value = {seat_level(n, k)} }}\n\t\t}}\n" for k, (n, _) in SEATS.items())
    found = "".join(f"\tif = {{\n\t\tlimit = {{ var:hb_ym_lv = {n} }}\n\t\tcreate_building = {{ building = building_hb_admin level = {n} reserves = 1 }}\n\t}}\n" for n in range(1, 81))
    rivers = "".join(f"""		random_scope_state = {{	# {note}
			limit = {{ state_region = s:STATE_{k} NOT = {{ has_building = building_hb_river }} }}
			create_building = {{ building = building_hb_river level = {n} reserves = 1 activate_production_methods = {{ pm_hb_river_{way} pm_hb_river_full }} }}
			hb_rv_new = yes
			set_variable = {{ name = hb_rv_real value = {real} }}
			set_variable = {{ name = hb_rv_rep value = {rep} }}
		}}
""" for k, (n, real, rep, way, note) in RIVERS.items())
    caps = "\t\t\tset_variable = {{ name = hb_rv_max value = {{ value = arable_land divide = 150 min = 0 max = 2 floor = yes }} }}\n".replace("{{", "{").replace("}}", "}")
    for names, n in ((RIVER_TRAITS, 6), (DELTAS, 12)):
        caps += "\t\t\tif = {\n\t\t\t\tlimit = { OR = { " + " ".join(f"has_state_trait = state_trait_{x}" for x in names) + f" }} }}\n\t\t\t\tset_variable = {{ name = hb_rv_max value = {n} }}\n\t\t\t}}\n"
    for k, n in {**{k: dike_level(v[0]) for k, v in DIKES.items()}, **LOWLANDS}.items():
        caps += f"\t\t\tif = {{\n\t\t\t\tlimit = {{ state_region = s:STATE_{k} }}\n\t\t\t\tset_variable = {{ name = hb_rv_max value = {n} }}\n\t\t\t}}\n"
    done = done.replace("\n\t", "\n\t\t\t").replace("\tif", "\t\t\tif", 1)
    write("common/scripted_effects/hb_yamen.txt", f"""
# 督抚衙门办厂：由 tools/hubu_yamen_gen.py 生成，勿手改。省（state scope）：hb_ym_job 盖的是哪一样  hb_ym_left 还差多少营造点
# 钱在 hb_prov 里付清了；这里只管工期、占用营造力、完工挂名、分红
hb_ym_month = {{	# 由 hb_p_month 在算完官办厂利之后调
	if = {{
		limit = {{ NOT = {{ has_variable = hb_ym_built }} }}
		set_variable = {{ name = hb_ym_built value = 0 }}
		set_variable = {{ name = hb_ym_pay value = 0 }}
	}}
	set_variable = {{ name = hb_ym_wage value = {{ value = var:hb_p_tax multiply = 0.06 }} }}
	if = {{	# 高工资：省库出钱给官吏，贪墨慢慢落下八点；省库见底便发不出
		limit = {{ var:hb_ym_pay = 1 var:hb_p_purse >= {{ value = var:hb_ym_wage multiply = 2 }} }}
		change_variable = {{ name = hb_p_purse subtract = var:hb_ym_wage }}
		change_local_variable = {{ name = hb_a_pool add = var:hb_ym_wage }}
		change_variable = {{ name = hb_p_graft subtract = 0.24 }}
		clamp_variable = {{ name = hb_p_graft min = 0 max = 60 }}
	}}
	if = {{
		limit = {{ has_variable = hb_ym_job }}
		hb_cq_work = yes	# 工期与工料钱，见 hb_build.txt
		if = {{
			limit = {{ var:hb_ym_left <= 0 }}
{done}			change_variable = {{ name = hb_ym_built add = 1 }}
			remove_variable = hb_ym_job
			remove_variable = hb_ym_left
			hb_cq_done = yes
		}}
	}}
	set_variable = {{ name = hb_ym_div value = 0 }}
	random_scope_building = {{	# 衙门分到的利，一半入省库，一半归衙门里的人
		limit = {{ is_building_type = building_hb_yamen weekly_profit > 0 }}
		set_local_variable = {{ name = hb_v value = {{ value = weekly_profit multiply = 2.175 }} }}
		save_temporary_scope_as = hb_ymb
	}}
	if = {{
		limit = {{ exists = scope:hb_ymb scope:hb_ymb.state = this }}
		set_variable = {{ name = hb_ym_div value = {{ value = local_var:hb_v max = {{ value = var:hb_p_tax multiply = 2 }} }} }}
		change_variable = {{ name = hb_p_gain add = var:hb_ym_div }}
		change_local_variable = {{ name = hb_a_pool subtract = var:hb_ym_div }}
	}}
}}
hb_ym_start = {{	# 开工：hb_q_pick 哪一样，$T$ 建筑
	set_variable = {{ name = hb_ym_job value = local_var:hb_q_pick }}
	set_variable = {{ name = hb_ym_left value = bt:building_$T$.required_construction }}
	set_variable = {{ name = hb_ym_need value = var:hb_ym_left }}
	remove_variable = hb_ym_free
}}
hb_act_ym_pay = {{
	if = {{
		limit = {{ hb_can_ym_pay = yes }}
		set_variable = {{ name = hb_ym_pay value = {{ value = 1 subtract = var:hb_ym_pay }} }}
		set_variable = {{ name = hb_ym_cd value = 1 months = 12 }}
	}}
}}
hb_ym_seed = {{	# country scope：每个省一座衙门，级数照管多少州县；原版的政府行政机构并进来
	set_variable = hb_ym_rep	# 有它就不许再盖政府行政机构
	every_scope_state = {{
		limit = {{ is_incorporated = yes OR = {{ NOT = {{ has_variable = hb_ym_lv }} NOT = {{ has_building = building_hb_admin }} }} }}
		if = {{
			limit = {{ NOT = {{ has_variable = hb_ym_lv }} }}
			hb_ym_size = yes
		}}
		else_if = {{	# 拆光了的，只补一级
			limit = {{ has_variable = hb_ad_set }}
			set_variable = {{ name = hb_ym_lv value = 1 }}
		}}
		set_variable = hb_ad_set
		if = {{
			limit = {{ NOT = {{ has_building = building_hb_admin }} }}
			hb_ym_found = yes
			hb_ym_tools = yes
		}}
	}}
	every_scope_state = {{	# 藩库，给省属的厂当业主
		limit = {{ is_incorporated = yes NOT = {{ has_building = building_hb_yamen }} }}
		create_building = {{ building = building_hb_yamen level = 1 reserves = 1 }}
	}}
	every_scope_state = {{
		limit = {{ has_building = building_government_administration }}
		hb_ym_take = yes
	}}
}}
# 一省换牌子：衙门先照旧机构的级数添足，人手过半（一级顶两级，差事不断）再撤旧的
hb_ym_take = {{
	set_local_variable = {{ name = hb_v value = 0 }}
	set_local_variable = {{ name = hb_n value = 0 }}
	set_local_variable = {{ name = hb_x value = 0 }}
	random_scope_building = {{
		limit = {{ is_building_type = building_government_administration }}
		set_local_variable = {{ name = hb_v value = level }}
	}}
	random_scope_building = {{
		limit = {{ is_building_type = building_hb_admin }}
		set_local_variable = {{ name = hb_n value = level }}
		set_local_variable = {{ name = hb_x value = occupancy }}
	}}
	if = {{
		limit = {{ local_var:hb_n < local_var:hb_v local_var:hb_n < 80 }}
		set_variable = {{ name = hb_ym_lv value = {{ value = local_var:hb_v max = 80 }} }}
		hb_ym_found = yes
		hb_ym_tools = yes
	}}
	else_if = {{
		limit = {{ local_var:hb_x >= 0.5 }}
		remove_building = building_government_administration
	}}
}}
hb_ym_tools = {{	# 有旧机构的照旧机构的文书办法，花费不变；没有的用本国会的最好的
	if = {{
		limit = {{ is_production_method_active = {{ building_type = building_government_administration production_method = pm_switch_boards }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_4 }}
	}}
	else_if = {{
		limit = {{ is_production_method_active = {{ building_type = building_government_administration production_method = pm_vertical_filing_cabinets }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_3 }}
	}}
	else_if = {{
		limit = {{ is_production_method_active = {{ building_type = building_government_administration production_method = pm_horizontal_drawer_cabinets }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_2 }}
	}}
	else_if = {{
		limit = {{ NOT = {{ has_building = building_government_administration }} owner = {{ has_technology_researched = central_planning }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_4 }}
	}}
	else_if = {{
		limit = {{ NOT = {{ has_building = building_government_administration }} owner = {{ has_technology_researched = central_archives }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_3 }}
	}}
	else_if = {{
		limit = {{ NOT = {{ has_building = building_government_administration }} owner = {{ has_technology_researched = centralization }} }}
		activate_production_method = {{ building_type = building_hb_admin production_method = pm_hb_ym_2 }}
	}}
}}
hb_ym_size = {{	# 大清照《清史稿》地理志，每十个州县一级（tools/hubu_history.py）；别国照人口
	set_variable = {{ name = hb_ym_lv value = {{ value = state_population divide = {PEOPLE_PER_LEVEL} round = yes min = 1 max = 12 }} }}
	if = {{
		limit = {{ owner = {{ c:CHI ?= this }} }}
{sizes}	}}
}}
hb_ym_found = {{
{found}}}
hb_rv_size = {{	# country scope：河工局上限，看堤有多长、水网多大；半数就够岁修
	every_scope_state = {{
		limit = {{ is_incorporated = yes OR = {{ NOT = {{ has_variable = hb_rv_max }} NOT = {{ has_modifier = hb_rv_mod_max }} }} }}
		if = {{
			limit = {{ NOT = {{ has_variable = hb_rv_max }} }}
{caps}			set_variable = {{ name = hb_rv_need value = {{ value = var:hb_rv_max divide = 2 ceiling = yes min = 1 }} }}
		}}
		if = {{
			limit = {{ var:hb_rv_max > 0 NOT = {{ has_modifier = hb_rv_mod_max }} }}
			add_modifier = {{ name = hb_rv_mod_max multiplier = var:hb_rv_max }}
		}}
	}}
}}
hb_rv_seed = {{	# country scope：大清 1836 年开局已有的河工，只摆一回
	if = {{
		limit = {{ c:CHI ?= this year = 1836 NOT = {{ has_variable = hb_rv_set }} }}
{rivers}	}}
	set_variable = hb_rv_set
}}
hb_ym_out = {{	# country scope，在 hb_pm、hb_prov 之后：产出栏的数，一月折成一周
	every_scope_state = {{
		limit = {{ has_building = building_hb_yamen has_variable = hb_p_got }}
		set_variable = {{ name = hb_yo_div value = {{ value = var:hb_ym_div divide = 4.35 }} }}
		set_variable = {{ name = hb_yo_got value = {{ value = var:hb_p_got divide = 4.35 }} }}
		hb_ym_out1 = {{ F = hb_pm_lijin_rev T = hb_yo_lj }}
		hb_ym_out1 = {{ F = hb_pm_aid_in T = hb_yo_aid }}
		set_variable = {{ name = hb_yo_purf value = {{ value = var:hb_p_purse divide = {{ value = var:hb_p_tax multiply = 12 min = 1 }} min = 0 max = 1 }} }}
		set_variable = {{ name = hb_yo_debf value = {{ value = var:hb_p_debt divide = {{ value = var:hb_p_tax multiply = 12 min = 1 }} min = 0 max = 1 }} }}
	}}
}}
hb_ym_out1 = {{	# 没有这笔钱就不列这一行
	if = {{
		limit = {{ has_variable = $F$ var:$F$ > 0 }}
		set_variable = {{ name = $T$ value = {{ value = var:$F$ divide = 4.35 }} }}
	}}
	else_if = {{
		limit = {{ has_variable = $T$ }}
		remove_variable = $T$
	}}
}}
# 堤况走势，由 hb_rv_one 每月末尾调：h 历月奏报 c 折线那一截的高度 s 斜法
hb_rv_hist = {{
	set_variable = {{ name = hb_ro_repf value = {{ value = var:hb_rv_rep divide = 100 }} }}
	set_variable = {{ name = hb_ro_capf value = {{ value = var:hb_rv_cap divide = 100 }} }}
	if = {{
		limit = {{ scope:hb_pc = {{ OR = {{ is_ai = no has_global_variable = hb_debug }} }} }}
{hist}	}}
}}
hb_ym_make = {{
{make}}}
# 引擎：给同一业主 N 级，是补到 N 级，不是加 N 级。从一级往上试，厂真涨了一级就停；十级还不涨，改记国有
hb_ym_put = {{
	set_local_variable = {{ name = hb_n0 value = 0 }}
	set_local_variable = {{ name = hb_n1 value = 0 }}
	random_scope_building = {{
		limit = {{ is_building_type = building_$T$ }}
		set_local_variable = {{ name = hb_n0 value = level }}
		set_local_variable = {{ name = hb_n1 value = level }}
	}}
{steps}	if = {{
		limit = {{ local_var:hb_n1 <= local_var:hb_n0 }}
		start_building_construction = building_$T$
	}}
}}
hb_ym_step = {{
	if = {{
		limit = {{ local_var:hb_n1 <= local_var:hb_n0 }}
		create_building = {{
			building = building_$T$
			add_ownership = {{ building = {{ type = building_hb_yamen country = scope:hb_pc levels = $L$ region = $R$ }} }}
			reserves = 1
		}}
		random_scope_building = {{
			limit = {{ is_building_type = building_$T$ }}
			set_local_variable = {{ name = hb_n1 value = level }}
		}}
	}}
}}
""")
    write("gui/map_list_panel.gui", patch_list())
    (MOD / "common/history/buildings").mkdir(parents=True, exist_ok=True)
    write("common/history/buildings/zz_hb_yamen.txt", history())
    write("common/scripted_triggers/hb_yamen.txt", "# 由 tools/hubu_yamen_gen.py 生成\nhb_ym_here = {\n\tOR = {\n" + "".join(f"\t\tstate_region = s:{s}\n" for s in st) + "\t}\n}")
    # can_construct_building 不看科技，完工时才报错；开工前先按原版的条件查一遍
    raw = "".join(f.read_text(encoding="utf-8-sig") for f in sorted((GAME / "common/buildings").glob("*.txt")))
    tech = ""
    for b in re.findall(r"hb_p_try = \{ T = (\w+) N", prov):
        body = re.search(rf"^building_{b} = \{{(.*?)^\}}", raw, re.S | re.M)[1]
        need = re.search(r"unlocking_technologies = \{([^}]*)\}", body)
        tech += f"\nhb_ym_tech_{b} = {{ owner = {{ " + (" ".join(f"has_technology_researched = {x}" for x in need[1].split()) if need else "always = yes") + " } }"
    with open(MOD / "common/scripted_triggers/hb_yamen.txt", "a", encoding="utf-8", newline="\n") as f:
        f.write(tech.lstrip("\n") + "\n")
    src = (ROOT / "mod/hubu/common/static_modifiers/hb_market.txt").read_text(encoding="utf-8-sig")
    body = re.search(r"hb_mod_cobuild = \{[^\n]*\n(.*?)\n\}", src, re.S)[1]
    write("common/static_modifiers/hb_yamen.txt", "# 由 tools/hubu_yamen_gen.py 生成\nhb_ym_mod_build = {	# 一周占去的营造点\n" + body + "\n}")
    write("gui/hubu_yamen.gui", out_gui())
    write("gui/building_details_panel.gui", patch())  # 原版的文件，不进仓库；游戏更新后重跑
    print(len(st), "州", len(jobs), "样厂")


if __name__ == "__main__":
    main()
