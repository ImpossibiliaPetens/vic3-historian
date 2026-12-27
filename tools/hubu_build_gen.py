"""建造力分三份：政府、地方、私人。生成脚本、文字、饼图贴图与建造面板里的那几块。

用法：python -X utf8 tools/hubu_build_gen.py
引擎只有政府、私人两条真队列。地方那份从全国建造力里扣出来，由脚本记账（省上的 hb_ym_job、hb_ym_left），完工归督抚衙门；
剩下的由引擎照经济法律分，玩家改了比例，就在 country_private_construction_allocation_mult 上补差。
"""
import re
from pathlib import Path

from hubu_text import tidy
from hubu_ui_kit import T, WIN, bar, bg, box, btn, cmp, img, ind, nine, num, pbar, pm, sgui, txt

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/hubu_difang"
GAME = Path("D:/steam/steamapps/common/Victoria 3/game")
P, S = "GetPlayer.MakeScope", "State.MakeScope"
SHARE = [("g", "政府", (63, 112, 204)), ("l", "地方", (210, 154, 60)), ("p", "私人", (70, 162, 148))]
CHUNK = 4  # 地方建造力少时，凑够这么多点才开一处，免得处处开工、处处盖不完
SITE = 60  # 一处一周最多几点
CAP = [("urbanization", 5), ("modern_sewerage", 5), ("steel_frame_buildings", 10), ("elevator", 10)]  # 原版之外每省多给几级建造部门：20 起，60 封顶
PIE = "gfx/interface/icons/hb_cq/"
LOC = "GetVariableSystem.Exists('hb_cq_loc')"


def write(rel: str, text: str) -> None:
    p = MOD / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\ufeff" + text.strip("\n") + "\n", encoding="utf-8", newline="\n")


def jobs() -> list[tuple[str, int, str]]:
    """省里会盖的二十来样：键、编号、图标。"""
    prov = (MOD / "common/scripted_effects/hb_prov.txt").read_text(encoding="utf-8-sig")
    raw = "".join(f.read_text(encoding="utf-8-sig") for f in sorted((GAME / "common/buildings").glob("*.txt")))
    out = []
    for b, n in re.findall(r"hb_p_try = \{ T = (\w+) N = (\d+) \}", prov):
        body = re.search(rf"^building_{b} = \{{(.*?)^\}}", raw, re.S | re.M)[1]
        out.append((b, int(n), re.search(r'icon = "([^"]+)"', body)[1]))
    return out


def effects() -> str:
    move = "".join(f"""hb_act_cq_{k} = {{ if = {{ limit = {{ hb_can_cq_{k} = yes }} hb_cq_move = {{ A = {k} B = {o[0]} C = {o[1]} M = {50 if k == "l" else 100} }} }} }}
""" for k, o in (("g", "lp"), ("l", "pg"), ("p", "lg")))
    capx = " ".join(f"if = {{ limit = {{ has_technology_researched = {t} }} add = {n} }}" for t, n in CAP)
    capm = "if = { limit = { has_technology_researched = urbanization } add = 15 } if = { limit = { has_technology_researched = urban_planning } add = 5 } " + " ".join(
        f"if = {{ limit = {{ has_technology_researched = {t} }} add = {n + 5} }}" for t, n in CAP[1:])
    spread = "\thb_cq_pass = yes\n" * 3
    return f"""
# 建造力分三份：由 tools/hubu_build_gen.py 生成，勿手改。每月入口 hb_cq_month（country scope），排在 hb_prov 之后
# hb_cq_g hb_cq_l hb_cq_p 政府、地方、私人各占几成（和为一百）  hb_cq_tot 全国一周几点  hb_cq_law 法律定私人占几成  hb_cq_d 我们在私人占比上补的差
# 省：hb_cq_pts 这一周分到几点  hb_cq_own 本省工匠  hb_cq_hire 雇外省的  hb_cq_out 本省建造部门出工  hb_cq_lv 建造部门几级
hb_cq_month = {{
	save_temporary_scope_as = hb_cqc
	if = {{
		limit = {{ NOT = {{ has_variable = hb_cq_l }} }}
		set_variable = {{ name = hb_cq_l value = 10 }}
		set_variable = {{ name = hb_cq_p value = 0 }}
		set_variable = {{ name = hb_cq_g value = 90 }}
		set_variable = {{ name = hb_cq_d value = 0 }}
		set_variable = {{ name = hb_cq_used value = 0 }}
	}}
	set_variable = {{ name = hb_cq_tot value = {{ value = modifier:country_construction_add add = var:hb_cq_used if = {{ limit = {{ has_variable = hb_mk_used }} add = var:hb_mk_used }} min = 0 }} }}
	set_variable = {{ name = hb_cq_law value = {{ value = modifier:country_private_construction_allocation_mult multiply = 100 subtract = var:hb_cq_d round = yes min = 0 max = 100 }} }}
	if = {{	# 没动过就跟着法律走
		limit = {{ NOT = {{ has_variable = hb_cq_set }} }}
		set_variable = {{ name = hb_cq_p value = {{ value = 100 subtract = var:hb_cq_l multiply = var:hb_cq_law divide = 100 round = yes }} }}
		set_variable = {{ name = hb_cq_g value = {{ value = 100 subtract = var:hb_cq_l subtract = var:hb_cq_p }} }}
	}}
	set_variable = {{ name = hb_cq_max value = {{ value = 0 {capm} }} }}
	set_local_variable = {{ name = hb_v value = 0 }}
	every_scope_state = {{
		limit = {{ is_incorporated = yes has_variable = hb_p_loy }}
		set_local_variable = {{ name = hb_y value = 0 }}
		random_scope_building = {{
			limit = {{ is_building_type = building_construction_sector }}
			set_local_variable = {{ name = hb_y value = level }}
		}}
		set_variable = {{ name = hb_cq_lv value = local_var:hb_y }}
		change_local_variable = {{ name = hb_v add = var:hb_cq_lv }}
		# 地方多占，督抚腰杆就硬；少于一成，督抚寒心
		if = {{
			limit = {{ scope:hb_cqc.var:hb_cq_l > 10 }}
			change_variable = {{ name = hb_p_pow add = {{ value = scope:hb_cqc.var:hb_cq_l subtract = 10 divide = 120 }} }}
			clamp_variable = {{ name = hb_p_pow min = 0 max = 100 }}
		}}
		else_if = {{
			limit = {{ scope:hb_cqc.var:hb_cq_l < 10 }}
			change_variable = {{ name = hb_p_loy subtract = {{ value = 10 subtract = scope:hb_cqc.var:hb_cq_l divide = 20 }} }}
			clamp_variable = {{ name = hb_p_loy min = 0 max = 100 }}
		}}
	}}
	set_variable = {{ name = hb_cq_lvs value = local_var:hb_v }}
	hb_cq_alloc = yes
}}
# 把地方那份分下去：先来的先盖，建造部门多的省多分
hb_cq_alloc = {{
	save_temporary_scope_as = hb_cqc
	set_variable = {{ name = hb_cq_loc value = {{ value = var:hb_cq_tot multiply = var:hb_cq_l divide = 100 }} }}
	set_variable = {{ name = hb_cq_n value = 0 }}
	every_scope_state = {{
		limit = {{ OR = {{ has_variable = hb_cq_pts has_variable = hb_ym_job }} }}
		set_variable = {{ name = hb_cq_pts value = 0 }}
		remove_variable = hb_cq_go
		if = {{
			limit = {{ has_variable = hb_ym_job }}
			if = {{
				limit = {{ NOT = {{ has_variable = hb_cq_age }} }}
				set_variable = {{ name = hb_cq_age value = {{ value = 0 if = {{ limit = {{ has_variable = hb_cq_lv }} add = {{ value = var:hb_cq_lv divide = 100 }} }} }} }}
			}}
			scope:hb_cqc = {{ change_variable = {{ name = hb_cq_n add = 1 }} }}
		}}
	}}
	set_local_variable = {{ name = hb_k value = {{ value = var:hb_cq_loc divide = {CHUNK} floor = yes min = 1 max = var:hb_cq_n }} }}
	if = {{
		limit = {{ var:hb_cq_loc <= 0 }}
		set_local_variable = {{ name = hb_k value = 0 }}
	}}
	while = {{
		count = 60
		limit = {{ local_var:hb_k >= 1 }}
		ordered_scope_state = {{
			limit = {{ has_variable = hb_ym_job NOT = {{ has_variable = hb_cq_go }} }}
			order_by = var:hb_cq_age
			position = 0
			set_variable = hb_cq_go
		}}
		change_local_variable = {{ name = hb_k subtract = 1 }}
	}}
{spread}	set_variable = {{ name = hb_cq_used value = {{ value = 0 every_scope_state = {{ limit = {{ has_variable = hb_cq_go }} add = var:hb_cq_pts }} every_scope_state = {{ limit = {{ has_variable = hb_rv_run }} add = 4 }} }} }}
	every_scope_state = {{
		limit = {{ has_variable = hb_p_loy }}
		hb_cq_show = yes
	}}
	clear_variable_list = hb_cq_list
	every_scope_state = {{
		limit = {{ has_variable = hb_cq_go }}
		save_temporary_scope_as = hb_cqs
		scope:hb_cqc = {{ add_to_variable_list = {{ name = hb_cq_list target = scope:hb_cqs }} }}
	}}
	every_scope_state = {{
		limit = {{ has_variable = hb_ym_job NOT = {{ has_variable = hb_cq_go }} }}
		save_temporary_scope_as = hb_cqs
		scope:hb_cqc = {{ add_to_variable_list = {{ name = hb_cq_list target = scope:hb_cqs }} }}
	}}
	# 政府、私人各几点，和界面上的饼图
	set_variable = {{ name = hb_cq_gv value = {{ value = var:hb_cq_tot multiply = var:hb_cq_g divide = 100 }} }}
	set_variable = {{ name = hb_cq_pv value = {{ value = var:hb_cq_tot multiply = var:hb_cq_p divide = 100 }} }}
	set_variable = {{ name = hb_cq_c1 value = {{ value = var:hb_cq_g divide = 100 }} }}
	set_variable = {{ name = hb_cq_c2 value = {{ value = var:hb_cq_g add = var:hb_cq_l divide = 100 }} }}
	# 从全国扣掉地方用的
	if = {{
		limit = {{ has_modifier = hb_ym_mod_build }}
		remove_modifier = hb_ym_mod_build
	}}
	if = {{
		limit = {{ var:hb_cq_used > 0 }}
		add_modifier = {{ name = hb_ym_mod_build multiplier = var:hb_cq_used days = 62 }}
	}}
	# 余下的里头私人该占几成；公司自己开工的算在私人那份里
	set_local_variable = {{ name = hb_v value = {{ value = var:hb_cq_p divide = {{ value = var:hb_cq_p add = var:hb_cq_g min = 1 }} multiply = {{ value = var:hb_cq_tot subtract = var:hb_cq_used min = 0 }} if = {{ limit = {{ has_variable = hb_mk_used }} subtract = var:hb_mk_used }} min = 0 }} }}
	set_local_variable = {{ name = hb_y value = {{ value = var:hb_cq_tot subtract = var:hb_cq_used if = {{ limit = {{ has_variable = hb_mk_used }} subtract = var:hb_mk_used }} min = 1 }} }}
	set_variable = {{ name = hb_cq_d value = {{ value = local_var:hb_v multiply = 100 divide = local_var:hb_y min = 0 max = 100 subtract = var:hb_cq_law round = yes }} }}
	if = {{
		limit = {{ has_modifier = hb_cq_mod_priv }}
		remove_modifier = hb_cq_mod_priv
	}}
	if = {{
		limit = {{ NOT = {{ var:hb_cq_d = 0 }} }}
		add_modifier = {{ name = hb_cq_mod_priv multiplier = var:hb_cq_d days = 62 }}
	}}
	# 私人比照旧少了，实业家不快；多了，种田的不快
	set_variable = {{ name = hb_cq_base value = {{ value = var:hb_cq_law multiply = 0.9 round = yes }} }}
	set_variable = {{ name = hb_cq_less value = {{ value = var:hb_cq_base subtract = var:hb_cq_p min = 0 }} }}
	set_variable = {{ name = hb_cq_more value = {{ value = var:hb_cq_p subtract = var:hb_cq_base min = 0 }} }}
	set_variable = {{ name = hb_cq_less5 value = {{ value = var:hb_cq_less divide = 5 floor = yes }} }}
	set_variable = {{ name = hb_cq_more5 value = {{ value = var:hb_cq_more divide = 5 floor = yes }} }}
	hb_cq_like = {{ M = hb_cq_mod_ind V = hb_cq_less5 }}
	hb_cq_like = {{ M = hb_cq_mod_rur V = hb_cq_more5 }}
	set_variable = {{ name = hb_cq_lup value = {{ value = var:hb_cq_l subtract = 10 min = 0 }} }}
	set_variable = {{ name = hb_cq_ldn value = {{ value = 10 subtract = var:hb_cq_l min = 0 }} }}
	set_variable = {{ name = hb_cq_lupy value = {{ value = var:hb_cq_lup divide = 10 }} }}
	set_variable = {{ name = hb_cq_ldny value = {{ value = var:hb_cq_ldn multiply = 0.6 }} }}
}}
hb_cq_like = {{
	if = {{
		limit = {{ has_modifier = $M$ }}
		remove_modifier = $M$
	}}
	if = {{
		limit = {{ var:$V$ > 0 }}
		add_modifier = {{ name = $M$ multiplier = var:$V$ days = 62 }}
	}}
}}
hb_cq_pass = {{	# 照分量铺一遍，到顶的下一遍不再加
	set_local_variable = {{ name = hb_v value = {{ value = var:hb_cq_loc every_scope_state = {{ limit = {{ has_variable = hb_cq_go }} subtract = var:hb_cq_pts }} min = 0 }} }}
	set_local_variable = {{ name = hb_y value = {{ value = 0 every_scope_state = {{ limit = {{ has_variable = hb_cq_go var:hb_cq_pts < {SITE} }} add = {{ value = var:hb_cq_lv min = 1 }} }} }} }}
	if = {{
		limit = {{ local_var:hb_v > 0.01 local_var:hb_y > 0 }}
		every_scope_state = {{
			limit = {{ has_variable = hb_cq_go }}
			set_variable = {{ name = hb_cq_pts value = {{ value = var:hb_cq_lv min = 1 multiply = local_var:hb_v divide = local_var:hb_y add = var:hb_cq_pts max = {{ value = var:hb_ym_left divide = 4.35 add = 0.05 }} max = {SITE} }} }}
		}}
	}}
}}
hb_cq_show = {{	# 省上给界面看的数
	set_variable = {{ name = hb_cq_out value = {{ value = scope:hb_cqc.var:hb_cq_tot multiply = var:hb_cq_lv divide = {{ value = scope:hb_cqc.var:hb_cq_lvs min = 1 }} }} }}
	set_variable = {{ name = hb_cq_lvf value = {{ value = var:hb_cq_lv divide = 60 max = 1 }} }}
	set_variable = {{ name = hb_cq_mxf value = {{ value = scope:hb_cqc.var:hb_cq_max divide = 60 max = 1 }} }}
	if = {{
		limit = {{ has_variable = hb_ym_job }}
		if = {{
			limit = {{ NOT = {{ has_variable = hb_ym_need }} }}
			set_variable = {{ name = hb_ym_need value = var:hb_ym_left }}
			set_variable = hb_ym_free	# 改版前就付清了钱的
		}}
		set_variable = {{ name = hb_cq_own value = {{ value = var:hb_cq_pts max = var:hb_cq_out }} }}
		set_variable = {{ name = hb_cq_hire value = {{ value = var:hb_cq_pts subtract = var:hb_cq_own }} }}
		set_variable = {{ name = hb_cq_cost value = 0 }}
		if = {{
			limit = {{ NOT = {{ has_variable = hb_ym_free }} }}
			set_variable = {{ name = hb_cq_cost value = {{ value = var:hb_cq_hire multiply = 1.3 add = var:hb_cq_own multiply = {{ value = scope:hb_cqc.var:hb_mk_cpp min = 200 max = 3000 }} }} }}
		}}
		set_variable = {{ name = hb_cq_prog value = {{ value = 1 subtract = {{ value = var:hb_ym_left divide = {{ value = var:hb_ym_need min = 1 }} }} min = 0 max = 1 }} }}
		set_variable = {{ name = hb_cq_wk value = {{ value = var:hb_ym_left divide = {{ value = var:hb_cq_pts min = 0.01 }} ceiling = yes max = 999 }} }}
		if = {{
			limit = {{ NOT = {{ has_variable = hb_cq_idle }} }}
			set_variable = {{ name = hb_cq_idle value = 0 }}
		}}
	}}
}}
# 省上一月的工程（由 hb_ym_month 调，hb_a_pool、hb_a_tre 是 hb_p_month 里的）：盖多少付多少，省库出三成、借七成；借不动就全由省库出，再不够便停工
hb_cq_work = {{
	if = {{
		limit = {{ NOT = {{ has_variable = hb_cq_pts }} }}
		set_variable = {{ name = hb_cq_pts value = 0 }}
	}}
	if = {{	# 旧存档头一个月还没有
		limit = {{ has_variable = hb_cq_age }}
		change_variable = {{ name = hb_cq_age add = 1 }}
	}}
	set_local_variable = {{ name = hb_n value = {{ value = var:hb_cq_pts multiply = 4.35 max = var:hb_ym_left }} }}
	if = {{
		limit = {{ NOT = {{ has_variable = hb_ym_free }} local_var:hb_n > 0 }}
		set_local_variable = {{ name = hb_x value = {{ value = scope:hb_pc.var:hb_mk_cpp min = 200 max = 3000 multiply = local_var:hb_n }} }}	# 工料
		set_local_variable = {{ name = hb_y value = {{ value = local_var:hb_x multiply = 0.3 multiply = var:hb_cq_hire divide = {{ value = var:hb_cq_pts min = 0.01 }} }} }}	# 雇外省的加价
		set_local_variable = {{ name = hb_z value = {{ value = hb_p_sv_debtcap subtract = var:hb_p_debt min = 0 }} }}	# 还借得动多少
		set_local_variable = {{ name = hb_f value = {{ value = var:hb_p_purse min = 0 add = local_var:hb_z divide = {{ value = local_var:hb_x add = local_var:hb_y min = 1 }} max = 1 }} }}
		set_local_variable = {{ name = hb_n value = {{ value = local_var:hb_n multiply = local_var:hb_f }} }}
		set_local_variable = {{ name = hb_x value = {{ value = local_var:hb_x multiply = local_var:hb_f }} }}
		set_local_variable = {{ name = hb_y value = {{ value = local_var:hb_y multiply = local_var:hb_f }} }}
		set_local_variable = {{ name = hb_z value = {{ value = local_var:hb_x add = local_var:hb_y multiply = 0.7 max = local_var:hb_z }} }}
		change_variable = {{ name = hb_p_debt add = local_var:hb_z }}
		change_variable = {{ name = hb_p_purse subtract = {{ value = local_var:hb_x add = local_var:hb_y subtract = local_var:hb_z }} }}
		change_local_variable = {{ name = hb_a_pool subtract = local_var:hb_z }}
		change_local_variable = {{ name = hb_a_pool add = local_var:hb_y }}
		change_local_variable = {{ name = hb_a_tre add = local_var:hb_x }}
		if = {{
			limit = {{ local_var:hb_f < 0.1 }}
			change_variable = {{ name = hb_cq_idle add = 1 }}
		}}
		else = {{ set_variable = {{ name = hb_cq_idle value = 0 }} }}
	}}
	change_variable = {{ name = hb_ym_left subtract = local_var:hb_n }}
}}
hb_cq_done = {{	# 完工或作废
	remove_variable = hb_ym_need
	remove_variable = hb_ym_free
	remove_variable = hb_cq_age
	remove_variable = hb_cq_idle
	remove_variable = hb_cq_go
	set_variable = {{ name = hb_cq_pts value = 0 }}
}}
# 动 A 家 scope:v 分，B、C 两家照原来的大小分摊；地方最多五成
hb_cq_move = {{
	set_variable = hb_cq_set
	set_local_variable = {{ name = hb_n value = {{ value = var:hb_cq_$A$ add = scope:v min = 0 max = $M$ }} }}
	set_local_variable = {{ name = hb_v value = {{ value = 100 subtract = local_var:hb_n }} }}
	set_local_variable = {{ name = hb_y value = {{ value = var:hb_cq_$B$ add = var:hb_cq_$C$ }} }}
	if = {{
		limit = {{ local_var:hb_y > 0 }}
		set_local_variable = {{ name = hb_x value = {{ value = var:hb_cq_$B$ multiply = local_var:hb_v divide = local_var:hb_y round = yes min = 0 max = local_var:hb_v }} }}
	}}
	else = {{ set_local_variable = {{ name = hb_x value = {{ value = local_var:hb_v divide = 2 floor = yes }} }} }}
	set_variable = {{ name = hb_cq_$A$ value = local_var:hb_n }}
	set_variable = {{ name = hb_cq_$B$ value = local_var:hb_x }}
	set_variable = {{ name = hb_cq_$C$ value = {{ value = local_var:hb_v subtract = local_var:hb_x }} }}
	if = {{
		limit = {{ var:hb_cq_l > 50 }}
		change_variable = {{ name = hb_cq_g add = {{ value = var:hb_cq_l subtract = 50 }} }}
		set_variable = {{ name = hb_cq_l value = 50 }}
	}}
	hb_cq_alloc = yes
}}
{move}hb_cq_cap = {{	# 每国：每省建造部门上限，原版三十级之外再补，只在科技变了时动
	set_local_variable = {{ name = hb_v value = {{ value = 0 {capx} }} }}
	if = {{
		limit = {{ OR = {{ NOT = {{ has_variable = hb_cq_cx }} NOT = {{ var:hb_cq_cx = local_var:hb_v }} }} }}
		set_variable = {{ name = hb_cq_cx value = local_var:hb_v }}
		if = {{
			limit = {{ has_modifier = hb_cq_mod_cap }}
			remove_modifier = hb_cq_mod_cap
		}}
		if = {{
			limit = {{ local_var:hb_v > 0 }}
			add_modifier = {{ name = hb_cq_mod_cap multiplier = local_var:hb_v }}
		}}
	}}
}}
"""


def mods() -> str:
    m = lambda n, k, v, i="negative": f"{n} = {{\n\ticon = gfx/interface/icons/timed_modifier_icons/modifier_gear_{i}.dds\n\t{k} = {v}\n}}\n"
    return ("# 由 tools/hubu_build_gen.py 生成\n" + m("hb_cq_mod_priv", "country_private_construction_allocation_mult", 0.01, "positive") + m("hb_cq_mod_ind", "interest_group_ig_industrialists_approval_add", -1)
            + m("hb_cq_mod_rur", "interest_group_ig_rural_folk_approval_add", -1) + m("hb_cq_mod_cap", "state_building_construction_sector_max_level_add", 1, "positive"))


def triggers() -> str:
    return "# 由 tools/hubu_build_gen.py 生成\n" + "".join(
        f"hb_can_cq_{k} = {{\n\thas_variable = hb_cq_{k}\n\tOR = {{\n\t\tAND = {{ scope:v < 0 var:hb_cq_{k} > 0 }}\n\t\tAND = {{ scope:v > 0 var:hb_cq_{k} < {50 if k == 'l' else 100} }}\n\t}}\n}}\n" for k, *_ in SHARE)


def sguis() -> str:
    return "# 由 tools/hubu_build_gen.py 生成\n" + "".join(
        f"hb_ui_cq_{k} = {{\n\tscope = country\n\tsaved_scopes = {{ v }}\n\tis_shown = {{ is_player = yes }}\n\tis_valid = {{ hb_can_cq_{k} = yes }}\n\teffect = {{ hb_act_cq_{k} = yes }}\n}}\n" for k, *_ in SHARE) + (
        "hb_ui_cq_sel = {\n\tscope = state\n\tis_shown = { owner = { is_player = yes } }\n\tis_valid = { has_variable = hb_cq_lv }\n"
        "\teffect = {\n\t\tsave_temporary_scope_as = hb_cqs\n\t\towner = { set_variable = { name = hb_cq_sel value = scope:hb_cqs } }\n\t}\n}\n")


def V(v, f="0", s=P) -> str:
    return f"[{s}.Var('{v}').GetValue|{f}]"


def top() -> str:
    """饼图、三家加减、后果。"""
    pie = img(0, 0, 176, 176, PIE + "none.dds")
    for k, val in (("p", "1"), ("l", num("hb_cq_c2")), ("g", num("hb_cq_c1"))):
        pie += f'progresspie = {{ size = {{ 176 176 }} alwaystransparent = yes texture = "{PIE}{k}_pie.dds" framesize = {{ 256 256 }} frame = 2 min = 0 max = 1 value = {val} }}\n'
    s = box(14, 10, 176, 176, pie)
    show = {"g": "ConstructionPanel.ShowGovernmentConstructions", "p": "ConstructionPanel.ShowPrivateConstructions"}
    on = {"g": f"And(ConstructionPanel.IsShowingGovernmentConstructions, Not({LOC}))", "l": LOC, "p": f"And(ConstructionPanel.IsShowingPrivateConstructions, Not({LOC}))"}
    for i, (k, n, _) in enumerate(SHARE):
        y = 14 + 58 * i
        r = nine(0, 0, 332, 52, "pit") + nine(0, 0, 332, 52, "gold", visible=f'"[{on[k]}]"')
        r += img(12, 17, 18, 18, PIE + k + ".dds") + txt(40, 0, 60, 52, f"HB_CQ_N_{k}", size=18)
        act = f"GetVariableSystem.Set('hb_cq_loc', 'yes')" if k == "l" else None
        r += f'button = {{ size = {{ 104 52 }} texture = "{T}clear.dds" effectname = "NoHighlight" ' + (f'onclick = "[{act}]"' if act else f"onclick = \"[GetVariableSystem.Clear('hb_cq_loc')]\" onclick = \"[{show[k]}]\"") + " }\n"
        for x, sign, t in ((108, -5, "－"), (204, 5, "＋")):
            ok, go = sgui(f"hb_ui_cq_{k}", val=sign)
            r += pm(x + 3, 11, 30, plus=sign > 0, tip=f"HB_CQ_TT_{k}", act=go, ok=ok)
        r += txt(146, 0, 56, 52, V(f"hb_cq_{k}") + "%", "hcenter", "#b", size=20) + txt(246, 0, 76, 52, V({"g": "hb_cq_gv", "l": "hb_cq_loc", "p": "hb_cq_pv"}[k], "1") + " 点", "right", "#variable", fontsize_min=11)
        s += box(204, y, 332, 52, r)
    out = box(0, 0, 540, 200, s).replace("\tposition = { 0 0 }\n", "")
    line = lambda k, v: (f'widget = {{\n\tsize = {{ 540 26 }}\n\tvisible = "[{cmp("gt", v, 0)}]"\n' + ind(txt(18, 0, 330, 26, f"HB_CQ_FX_{k}", alpha=0.75) + txt(330, 0, 192, 26, f"HB_CQ_FV_{k}", "right")) + "}\n")
    out += line("LESS", "hb_cq_less5") + line("MORE", "hb_cq_more5") + line("LUP", "hb_cq_lup") + line("LDN", "hb_cq_ldn")
    return out + "widget = { size = { 540 8 } }\n"


def row() -> str:
    ic = "".join(img(4, 4, 34, 34, i, visible=f'"[{cmp("eq", "hb_ym_job", n, S)}]"') for _, n, i in jobs())
    pick = sgui("hb_ui_cq_sel", S)[1]
    on = f"And({P}.Var('hb_cq_sel').IsSet, ObjectsEqual({P}.Var('hb_cq_sel').GetState.Self, State.Self))"
    s = ('background = { using = fade_right_entry_header_colored color = { 0.62 0.43 0.14 1 } }\n' + ic
         + pbar(44, 8, 488, 26, num("hb_cq_prog", S), "seg_teal")
         + txt(54, 7, 230, 28, "HB_CQ_ROW") + txt(290, 7, 100, 28, V("hb_cq_pts", "1", S), "right", "#variable", visible=f'"[{cmp("gt", "hb_cq_pts", 0, S)}]"')
         + txt(396, 7, 126, 28, f"[State.GetCustom('hb_cq_left')]", "right") + nine(0, 0, 540, 42, "gold", 4, visible=f'"[{on}]"'))
    s += f'button = {{ size = {{ 100% 100% }} texture = "{T}glow.dds" alpha = 0 effectname = "NoHighlight" using = tooltip_ne tooltip = "HB_CQ_ROW_TT" onclick = "[{pick}]" onrightclick = "[InformationPanelBar.OpenStatePanelTab(State.AccessSelf, \'hubu\')]" }}\n'
    return f'widget = {{\n\tsize = {{ 540 42 }}\n\tdatacontext = "[Scope.GetState]"\n' + ind(s) + "}\n"


def card() -> str:
    """右边的小窗：点哪一省，看哪一省。"""
    v = lambda k, f="1": V(k, f, S)
    h = lambda y, a, b: txt(16, y, 190, 28, a, fmt="#b", size=17) + txt(150, y, 194, 28, b, "right", "#variable", size=17, fontsize_min=11)
    l = lambda y, a, b, f="": txt(16, y, 230, 24, a, alpha=0.75) + txt(190, y, 154, 24, b, "right", f, fontsize_min=11)
    cut = lambda y: img(0, y, 360, 1, "rule")
    s = nine(0, 0, 360, 56, "bar", 4) + txt(16, 0, 180, 56, "[State.GetNameNoFormatting]", fmt="#b", size=24) + txt(140, 0, 168, 56, "HB_CQ_MAN", "right", fontsize_min=11)
    s += f"close_button = {{ position = {{ 314 10 }} size = {{ 36 36 }} onclick = \"[GetVariableSystem.Set('hb_cq_shut', 'yes')]\" }}\n"
    s += h(64, "HB_CQ_SEC", f"{v('hb_cq_lv', '0')} / {V('hb_cq_max')} 级")
    s += nine(16, 96, 328, 18, "pit", 4) + bar(17, 98, 326, 14, num("hb_cq_mxf", S), "bronze") + pbar(16, 96, 328, 18, num("hb_cq_lvf", S), "seg_gold", bare=True)
    s += "".join(img(17 + round(326 * k / 12), 98, 1, 14, "pit_flat") for k in range(1, 12))
    s += l(118, "HB_CQ_OUT", v("hb_cq_out") + " 点") + cut(148)
    busy = f"{S}.Var('hb_ym_job').IsSet"
    a = h(0, "HB_CQ_NOW", "[State.GetCustom('hb_cq_left')]") + l(32, "HB_CQ_OWN", v("hb_cq_own") + " 点") + l(56, "HB_CQ_HIRE", v("hb_cq_hire") + " 点")
    a += img(16, 82, 328, 1, "rule") + l(86, "HB_CQ_SUM", v("hb_cq_pts") + " 点", "#b")
    s += box(0, 154, 360, 116, a, vis=busy) + box(0, 154, 360, 116, txt(16, 0, 328, 28, "HB_CQ_IDLE", alpha=0.75), vis=f"Not({busy})")
    s += cut(274) + h(280, "HB_CQ_PURSE", "@money!" + v("hb_p_purse", "D"))
    s += l(312, "HB_CQ_DEBT", "@money!" + v("hb_p_debt", "D")) + box(0, 336, 360, 26, l(0, "HB_CQ_COST", "@money!-" + v("hb_cq_cost", "D"), "#n"), vis=busy) + l(360, "HB_CQ_TO", "HB_CQ_TO_V")
    inner = f'widget = {{\n\tdatacontext = "[{P}.Var(\'hb_cq_sel\').GetState]"\n\tsize = {{ 360 396 }}\n' + ind(WIN + s) + "}\n"
    vis = f"And(And(InformationPanel.IsTabSelected('default'), {LOC}), And({P}.Var('hb_cq_sel').IsSet, Not(GetVariableSystem.Exists('hb_cq_shut'))))"
    return f'widget = {{\n\tposition = {{ 622 90 }}\n\tsize = {{ 360 396 }}\n\tvisible = "[{vis}]"\n' + ind(inner) + "}\n"


def gui() -> str:
    lst = (f'flowcontainer = {{\n\tvisible = "[{LOC}]"\n\tdirection = vertical\n\tparentanchor = hcenter\n\tdatamodel = "[{P}.GetList(\'hb_cq_list\')]"\n\titem = {{\n' + ind(row(), 2) + "\t}\n}\n")
    lst += f'textbox = {{ visible = "[And({LOC}, EqualTo_CFixedPoint({P}.Var(\'hb_cq_n\').GetValue, \'(CFixedPoint)0\'))]" size = {{ 540 60 }} align = center|nobaseline text = "HB_CQ_NONE" }}\n'
    mine = f"And(Country.IsLocalPlayer, {P}.Var('hb_cq_c1').IsSet)"
    return ("# 由 tools/hubu_build_gen.py 生成，勿手改。嵌在原版建造面板里\ntypes hubu_build_types\n{\n"
            + ind(f'type hb_cq_top = flowcontainer {{\n\tvisible = "[{mine}]"\n\tdirection = vertical\n\tparentanchor = hcenter\n' + ind(top()) + "}\n"
                  + f'type hb_cq_rows = flowcontainer {{\n\tvisible = "[{mine}]"\n\tdirection = vertical\n\tparentanchor = hcenter\n' + ind(lst) + "}\n"
                  + f'type hb_cq_card = widget {{\n\tsize = {{ 1 1 }}\n\tvisible = "[{P}.Var(\'hb_cq_c1\').IsSet]"\n' + ind(card()) + "}\n") + "}")


def sub(t: str, old: str, new: str, n: int = 1) -> str:
    if t.count(old) != n:
        raise SystemExit(f"原版建造面板变了样，认不出这一处（{t.count(old)} 处）：" + old.strip()[:70])
    return t.replace(old, new)


def patch() -> None:
    """原版两个文件添上地方一家。不进仓库；游戏更新后重跑一遍。"""
    read = lambda f: (GAME / "gui" / f).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    q = read("construction_queue.gui")
    q = sub(q, "\t\tmargin_bottom = 10\n\n\t\tflowcontainer = {\n\t\t\tparentanchor = hcenter\n\t\t\tdirection = vertical\n\n\t\t\tbackground = {\n\t\t\t\tusing = dark_area\n",
            "\t\tmargin_bottom = 10\n\n\t\thb_cq_top = {}\n\n\t\tflowcontainer = {\n\t\t\tparentanchor = hcenter\n\t\t\tdirection = vertical\n\n\t\t\tbackground = {\n\t\t\t\tusing = dark_area\n")
    for k in ("Government", "Private"):
        q = sub(q, f'visible = "[Not(ConstructionPanel.IsShowing{k}Constructions)]"', f'visible = "[Or({LOC}, Not(ConstructionPanel.IsShowing{k}Constructions))]"')
        q = sub(q, f'visible = "[ConstructionPanel.IsShowing{k}Constructions]"', f'visible = "[And(Not({LOC}), ConstructionPanel.IsShowing{k}Constructions)]"')
        q = sub(q, f'onclick = "[ConstructionPanel.Show{k}Constructions]"', f"onclick = \"[GetVariableSystem.Clear('hb_cq_loc')]\"\n\t\t\t\t\t\t\t\tonclick = \"[ConstructionPanel.Show{k}Constructions]\"")
        q = sub(q, f'visible = "[And(ConstructionPanel.IsShowing{k}Constructions, Not(IsDataModelEmpty', f'visible = "[And(And(Not({LOC}), ConstructionPanel.IsShowing{k}Constructions), Not(IsDataModelEmpty')
    a = q.index("\t\t\t\t\t\tfilter_button = {\n\t\t\t\t\t\t\tvisible = \"[Or(" + LOC + ", Not(ConstructionPanel.IsShowingPrivate")
    one = lambda t, v, act: (f'\t\t\t\t\t\t{t} = {{\n\t\t\t\t\t\t\tvisible = "[And({P}.Var(\'hb_cq_c1\').IsSet, {v})]"\n\t\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n\t\t\t\t\t\t\tlayoutpolicy_vertical = expanding\n'
                             f'\t\t\t\t\t\t\ttooltip = "HB_CQ_F_TT"\n\t\t\t\t\t\t\tblockoverride "size" {{ size = {{ 0 34 }} }}\n{act}\t\t\t\t\t\t\tblockoverride "text" {{ text = "HB_CQ_F" }}\n\t\t\t\t\t\t}}\n\n')
    q = q[:a] + one("filter_button", f"Not({LOC})", f"\t\t\t\t\t\t\tblockoverride \"onclick\" {{ onclick = \"[GetVariableSystem.Set('hb_cq_loc', 'yes')]\" }}\n") + one("filter_background_selected", LOC, "") + q[a:]
    q = sub(q, "\t\t# PRIVATE CONSTRUCTION QUEUE\n", "\t\thb_cq_rows = {}\n\n\t\t# PRIVATE CONSTRUCTION QUEUE\n")
    q = sub(q, 'visible = "[Not(Country.HasConstructionQueued)]"', f'visible = "[And(Not({LOC}), Not(Country.HasConstructionQueued))]"')
    q = sub(q, 'text = "CONSTRUCTION_QUEUE_FILTER_SUMMARY"', f"text = \"[SelectLocalization({LOC}, 'HB_CQ_N2', 'CONSTRUCTION_QUEUE_FILTER_SUMMARY')]\"")
    write("gui/construction_queue.gui", q)
    p = read("construction_panel.gui")
    p = sub(p, '\t\tname = "construction_panel"\n', '\t\tname = "construction_panel"\n\n\t\thb_cq_card = {}\n')
    p = sub(p, "visible = \"[InformationPanel.IsTabSelected('default')]\"\n\n\n\t\t\t\tdivider_clean", f"visible = \"[And(Not({LOC}), InformationPanel.IsTabSelected('default'))]\"\n\n\n\t\t\t\tdivider_clean")
    write("gui/construction_panel.gui", p)


def texts() -> dict:
    v = lambda k, f="1": V(k, f, S)
    d = {"HB_CQ_SUB": "－", "HB_CQ_ADD": "＋", "HB_CQ_X": "×", "HB_CQ_N2": "地方建造", "HB_CQ_F": "地方（" + V("hb_cq_n") + "）", "HB_CQ_F_TT": "#header 地方#!\\n各省督抚衙门自己办的厂",
         "HB_CQ_FX_LESS": f"私人比照旧的 {V('hb_cq_base')}% 少 {V('hb_cq_less')}%", "HB_CQ_FV_LESS": f"实业家赞同 #n -{V('hb_cq_less5')}#!",
         "HB_CQ_FX_MORE": f"私人比照旧的 {V('hb_cq_base')}% 多 {V('hb_cq_more')}%", "HB_CQ_FV_MORE": f"农民赞同 #n -{V('hb_cq_more5')}#!",
         "HB_CQ_FX_LUP": f"地方比开局的 10% 多 {V('hb_cq_lup')}%", "HB_CQ_FV_LUP": f"督抚实力每年 +{V('hb_cq_lupy', '1')}",
         "HB_CQ_FX_LDN": f"地方比开局的 10% 少 {V('hb_cq_ldn')}%", "HB_CQ_FV_LDN": f"督抚向心每年 #n -{V('hb_cq_ldny', '1')}#!",
         "HB_CQ_ROW": "[State.GetNameNoFormatting] [State.GetCustom('hb_cq_job')]", "HB_CQ_ROW_TT": f"#header $HB_CQ_ROW$#!\\n还差 {v('hb_ym_left', '0')} 点\\n本省工匠 {v('hb_cq_own')} 点，雇外省 {v('hb_cq_hire')} 点\\n一周工料 @money!{v('hb_cq_cost', 'D')}\\n右键：省政页",
         "HB_CQ_LEFT_NO": f"没钱，停工 {v('hb_cq_idle', '0')} 月", "HB_CQ_LEFT_Q": "队列中", "HB_CQ_LEFT_W": f"{v('hb_cq_wk', '0')} 周",
         "HB_CQ_MAN": "督抚 [State.GetCustom('hb_v_p_name')]", "HB_CQ_SEC": "建造部门", "HB_CQ_OUT": "一周出工", "HB_CQ_NOW": "在盖 [State.GetCustom('hb_cq_job')]", "HB_CQ_OWN": "本省工匠", "HB_CQ_HIRE": "雇外省工匠，贵三成",
         "HB_CQ_SUM": "合计每周", "HB_CQ_IDLE": "没有工程，不分点数", "HB_CQ_PURSE": "省库", "HB_CQ_DEBT": "省债", "HB_CQ_COST": "一周工料，省库三成、借七成", "HB_CQ_TO": "盖完归", "HB_CQ_TO_V": "[State.GetNameNoFormatting]督抚衙门",
         "HB_CQ_NONE": "各省眼下没有工程", "hb_cq_mod_priv": "户部·玩家定的私人份额", "hb_cq_mod_ind": "户部·私人建造份额少了", "hb_cq_mod_rur": "户部·私人建造份额多了", "hb_cq_mod_cap": "户部·建造部门上限"}
    d |= {"HB_CQ_TT_g": "每次 5%，另两家照大小分摊。私人比照旧少，每 5% 实业家赞同 -1；地方少于一成，督抚向心慢慢落",
          "HB_CQ_TT_l": "每次 5%，最多 50%。多于一成，督抚实力慢慢涨；少于一成，督抚向心慢慢落",
          "HB_CQ_TT_p": "每次 5%，另两家照大小分摊。比照旧少，每 5% 实业家赞同 -1；多，每 5% 农民赞同 -1"}
    d |= {f"HB_CQ_N_{k}": n for k, n, _ in SHARE}
    return d


def pics() -> None:
    from PIL import Image, ImageDraw
    out = MOD / PIE
    out.mkdir(parents=True, exist_ok=True)

    def disk(c, a=255):
        im = Image.new("RGBA", (1024, 1024), c + (0,))
        d = ImageDraw.Draw(im)
        for i in range(60):  # 边上略暗，像原版的饼
            k = 0.72 + 0.28 * min(1, i / 45)
            d.ellipse((34 + i, 34 + i, 989 - i, 989 - i), fill=tuple(round(x * k) for x in c) + (a,))
        return im.resize((256, 256), Image.LANCZOS)
    base = Image.new("RGBA", (1024, 1024), (138, 108, 60, 0))
    ImageDraw.Draw(base).ellipse((4, 4, 1019, 1019), fill=(138, 108, 60, 255))
    ImageDraw.Draw(base).ellipse((18, 18, 1005, 1005), fill=(13, 16, 17, 255))
    base.resize((256, 256), Image.LANCZOS).save(out / "none.dds")
    for k, _, c in SHARE:
        Image.new("RGBA", (16, 16), c + (255,)).save(out / f"{k}.dds")
        two = Image.new("RGBA", (512, 256), c + (0,))
        two.paste(disk(c), (256, 0))
        two.save(out / f"{k}_pie.dds")


def main() -> None:
    write("common/scripted_effects/hb_build.txt", effects())
    write("common/static_modifiers/hb_build.txt", mods())
    write("common/scripted_triggers/hb_build.txt", triggers())
    write("common/scripted_guis/hb_build.txt", sguis())
    write("common/customizable_localization/hb_build.txt", "# 由 tools/hubu_build_gen.py 生成\nhb_cq_job = {\n\ttype = state\n"
          + "".join(f"\ttext = {{ trigger = {{ has_variable = hb_ym_job var:hb_ym_job = {n} }} localization_key = building_{b} }}\n" for b, n, _ in jobs()) + "\ttext = { localization_key = HB_CQ_IDLE fallback = yes }\n}\n"
          + "hb_cq_left = {\n\ttype = state\n\ttext = { trigger = { has_variable = hb_cq_idle var:hb_cq_idle > 0 } localization_key = HB_CQ_LEFT_NO }\n"
            "\ttext = { trigger = { has_variable = hb_cq_pts var:hb_cq_pts > 0 } localization_key = HB_CQ_LEFT_W }\n\ttext = { localization_key = HB_CQ_LEFT_Q fallback = yes }\n}")
    write("localization/simp_chinese/hb_build_l_simp_chinese.yml", tidy("l_simp_chinese:\n" + "".join(f' {k}: "{v}"\n' for k, v in texts().items())))
    write("gui/hubu_build.gui", gui())
    patch()
    pics()
    print("建造面板写好")


if __name__ == "__main__":
    main()
