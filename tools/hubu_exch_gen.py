"""生成“交易所”：每行一个指数的脚本、文字与窗口。改行业只改 IND，再跑一遍。

用法：python -X utf8 tools/hubu_exch_gen.py
"""
from pathlib import Path

import hubu_ui_kit as van
from hubu_ui_kit import SLOPES, T, both, box, cmp, img, ind, line, num, sgui, txt, var
from hubu_ui_own import bg, btn, nine, slider

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/hubu"
# 门类 → （键、名、货物图标、建筑）
IND = [
    ("田亩", [("grain", "粮食", "grain", "rye_farm wheat_farm rice_farm maize_farm millet_farm"), ("cotton", "棉花", "fabric", "cotton_plantation"),
             ("silk", "蚕丝", "silk", "silk_plantation"), ("tea", "茶", "tea", "tea_plantation"), ("sugar", "糖", "sugar", "sugar_plantation"),
             ("tobacco", "烟草", "tobacco", "tobacco_plantation"), ("dye", "染料", "dye", "dye_plantation"), ("ranch", "牧业", "meat", "livestock_ranch")]),
    ("矿山", [("coal", "煤", "coal", "coal_mine"), ("iron", "铁", "iron", "iron_mine"), ("lead", "铅", "lead", "lead_mine"), ("sulfur", "硫磺", "sulfur", "sulfur_mine"),
             ("gold", "金", "gold", "gold_mine"), ("oil", "石油", "oil", "oil_rig"), ("rubber", "橡胶", "rubber", "rubber_plantation"), ("wood", "伐木", "wood", "logging_camp")]),
    ("轻工", [("textile", "织造", "clothes", "textile_mill"), ("furniture", "家具", "furniture", "furniture_manufactory"), ("glass", "玻璃", "glass", "glassworks"),
             ("paper", "造纸", "paper", "paper_mill"), ("food", "食品", "groceries", "food_industry")]),
    ("重工", [("steel", "钢铁", "steel", "steel_mill"), ("tools", "机器", "tools", "tooling_workshop"), ("motor", "发动机", "locomotives", "motor_industry"),
             ("auto", "汽车", "automobiles", "automotive_industry"), ("chem", "化肥", "fertilizer", "chemical_plant"), ("electric", "电器", "telephones", "electrics_industry"),
             ("power", "电力", "electricity", "power_plant"), ("explosive", "炸药", "explosives", "explosives_factory")]),
    ("军火", [("arms", "枪械", "small_arms", "arms_industry"), ("gun", "火炮", "artillery", "artillery_foundry"), ("ammo", "弹药", "ammunition", "munition_plant")]),
    ("交通", [("rail", "铁路", "transportation", "railway"), ("ship", "造船", "merchant_marine", "shipyard"), ("port", "港口", "clippers", "port")]),
]
ALL = [i for _, g in IND for i in g]
RISK = {"田亩": 0.85, "矿山": 1.25, "轻工": 1.0, "重工": 1.12, "军火": 1.2, "交通": 0.92}  # 要的年息是市面的几倍
H = 24  # 走势图留几个月
AUTO = [0, 10000, 20000, 50000, 100000, 200000, 500000]  # 每月自动买几档
MK = 99  # 选中“大盘”时的编号


def write(rel: str, text: str) -> None:
    p = MOD / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\ufeff" + text.strip("\n") + "\n", encoding="utf-8", newline="\n")


def effects() -> str:
    zero = "".join(f"\tset_local_variable = {{ name = hb_ixl_{k} value = 0 }}\n\tset_local_variable = {{ name = hb_ixp_{k} value = 0 }}\n" for k, *_ in ALL)
    loop = "".join(
        f"\t\t{'if' if n == 0 else 'else_if'} = {{\n\t\t\tlimit = {{ {b[0] if len(b) == 1 else 'OR = { ' + ' '.join(b) + ' }'} }}\n"
        f"\t\t\tchange_local_variable = {{ name = hb_ixl_{k} add = level }}\n\t\t\tchange_local_variable = {{ name = hb_ixp_{k} add = weekly_profit }}\n\t\t}}\n"
        for n, (k, _, _, bs) in enumerate(ALL) for b in [[f"is_building_type = building_{x}" for x in bs.split()]])
    each = lambda e: "".join(f"\t{e} = {{ K = {k} }}\n" for k, *_ in ALL)
    # 各行风险不同，要的年息也不同：田亩、码头稳，矿山、军火险
    one = "".join(f"\thb_ix_one = {{ K = {i[0]} Q = {round(5200 / RISK[g])} }}\n" for g, l in IND for i in l)
    sel = lambda eff: "".join(f"\t{'if' if n == 1 else 'else_if'} = {{\n\t\tlimit = {{ var:hb_ix_sel = {n} }}\n\t\t{eff} = {{ K = {i[0]} }}\n\t}}\n" for n, i in enumerate(ALL, 1))
    shift = lambda v: "".join(f"\tif = {{\n\t\tlimit = {{ has_variable = {v.format(i - 1)} }}\n\t\tset_variable = {{ name = {v.format(i)} value = var:{v.format(i - 1)} }}\n\t}}\n" for i in range(H, 1, -1))
    heach = "".join(f"\t\tif = {{\n\t\t\tlimit = {{ var:hb_ix_age_{k} >= 3 }}\n\t\t\thb_ix_hist = {{ K = {k} }}\n\t\t}}\n" for k, *_ in ALL)
    # 走势图：第 i 截从 i+1 月前连到 i 月前（i=1 最新）。c 高度 s 斜法，f 是合理价那条
    span = "".join(f"\tif = {{\n\t\tlimit = {{ has_variable = hb_ix_h{i}_$K$ }}\n\t\tset_local_variable = {{ name = hb_hi value = {{ value = local_var:hb_hi min = var:hb_ix_h{i}_$K$ min = var:hb_ix_f{i}_$K$ }} }}\n"
                   f"\t\tset_local_variable = {{ name = hb_lo value = {{ value = local_var:hb_lo max = var:hb_ix_h{i}_$K$ max = var:hb_ix_f{i}_$K$ }} }}\n\t}}\n" for i in range(1, H + 1))
    seg = "".join(
        f"\tset_variable = {{ name = hb_ix_$C$s{i} value = 0 }}\n\tset_variable = {{ name = hb_ix_$C$t{i} value = 0 }}\n\tset_variable = {{ name = hb_ix_$C$c{i} value = 0 }}\n\tset_variable = {{ name = hb_ix_$C$g{i} value = 0 }}\n"
        f"\tif = {{\n\t\tlimit = {{ has_variable = hb_ix_h{i + 1}_$K$ }}\n"
        + "".join(f"\t\tset_variable = {{ name = hb_ix_$C${m}{i} value = {{ value = var:hb_ix_{v}{i}_$K$ add = var:hb_ix_{v}{i + 1}_$K$ divide = 2 subtract = local_var:hb_lo divide = local_var:hb_rg }} }}\n"
                  f"\t\tset_variable = {{ name = hb_ix_$C${s}{i} value = {{ value = var:hb_ix_{v}{i}_$K$ subtract = var:hb_ix_{v}{i + 1}_$K$ divide = local_var:hb_rg multiply = {SLOPES} add = {SLOPES + 1} round = yes min = 1 max = {2 * SLOPES + 1} }} }}\n"
                  for v, m, s in (("h", "c", "s"), ("f", "g", "t")))
        + "\t}\n" for i in range(1, H))
    return f"""
# 交易所：由 tools/hubu_exch_gen.py 生成，勿手改。每月入口 hb_ix_month，在 hb_market 之后（country scope）
# 每行：hb_ix_lv_ 级数  hb_ix_pp_ 每级周利润（慢慢变）  hb_ix_base_ 挂牌时的合理价  hb_ix_px_ 指数  hb_ix_fv_ 该值的价  hb_ix_age_ 挂了几月
#       hb_ix_d1_ d2_ d3_ d4_ 本月涨跌里利润、利率、市面冷热、官家买卖各占多少点，相加等于涨跌  hb_ix_g_ 官家买卖把价抬了百分之几，每月退一成半
#       hb_ix_u_ 朝廷持有几份（一份一点一镑）  hb_ix_cost_ 本钱  hb_ix_ai_ 每月自动买第几档  mk ＝大盘，按市值合起来
# 选中的那一行抄进 hb_ix_s_*，下单的预算在 hb_ix_o_*
# 钱：买 国库 → 投资池（卖股的人）；卖 投资池 → 国库；分红 投资池 → 国库
hb_ix_month = {{
	if = {{
		limit = {{ NOT = {{ has_variable = hb_ix_ready }} }}
		set_variable = hb_ix_ready
		set_variable = {{ name = hb_ix_r0 value = {{ value = var:hb_felt add = 7 min = 3 }} }}
		set_variable = {{ name = hb_ix_h0 value = var:hb_heat }}
	}}
	if = {{
		limit = {{ NOT = {{ has_variable = hb_ix_v2 }} }}
		hb_ix_init = yes
	}}
{zero}	every_scope_building = {{
		limit = {{ is_buildable = yes is_government_funded = no is_subsistence_building = no }}
{loop}	}}
	set_local_variable = {{ name = hb_ixr value = {{ value = var:hb_felt add = 7 min = 3 }} }}
	set_variable = {{ name = hb_ix_div value = 0 }}
	set_variable = {{ name = hb_ix_val value = 0 }}
	set_variable = {{ name = hb_ix_costs value = 0 }}
	if = {{	# 头一回：原来就有的行业当场挂牌；日后新起的行业仍先量三个月
		limit = {{ has_variable = hb_ix_open1 }}
		remove_variable = hb_ix_open1
		hb_ix_all = yes
		hb_ix_all = yes
		set_variable = {{ name = hb_ix_div value = 0 }}
	}}
	hb_ix_all = yes
	if = {{
		limit = {{ var:hb_ix_div > 0 }}
		set_variable = {{ name = hb_ix_div value = {{ value = var:hb_ix_div max = {{ value = investment_pool min = 0 multiply = 0.05 }} }} }}
		add_investment_pool = {{ value = var:hb_ix_div multiply = -1 }}
		add_treasury = var:hb_ix_div
	}}
	set_variable = {{ name = hb_ix_r0 value = local_var:hb_ixr }}
	set_variable = {{ name = hb_ix_h0 value = var:hb_heat }}
	hb_ix_market = yes
	if = {{	# 走势只给玩家记
		limit = {{ OR = {{ is_ai = no has_global_variable = hb_debug }} }}
{heach}		if = {{
			limit = {{ var:hb_ix_age_mk >= 3 }}
			hb_ix_hist = {{ K = mk }}
			hb_ix_line = {{ K = mk C = m }}
		}}
		hb_ix_auto = yes
		hb_ix_show = yes
	}}
	if = {{
		limit = {{ has_global_variable = hb_debug }}
		debug_log = "HBE|[TimeKeeper.GetCurrentDate.GetString]|sel=[THIS.GetCountry.MakeScope.Var('hb_ix_sel').GetValue|0]|px=[THIS.GetCountry.MakeScope.Var('hb_ix_s_px').GetValue|3]|d1=[THIS.GetCountry.MakeScope.Var('hb_ix_s_d1').GetValue|3]|d2=[THIS.GetCountry.MakeScope.Var('hb_ix_s_d2').GetValue|3]|d3=[THIS.GetCountry.MakeScope.Var('hb_ix_s_d3').GetValue|3]|d4=[THIS.GetCountry.MakeScope.Var('hb_ix_s_d4').GetValue|3]|chg=[THIS.GetCountry.MakeScope.Var('hb_ix_s_chg').GetValue|3]|lv=[THIS.GetCountry.MakeScope.Var('hb_ix_s_lv').GetValue|1]|cap=[THIS.GetCountry.MakeScope.Var('hb_ix_s_cap').GetValue|0]|val=[THIS.GetCountry.MakeScope.Var('hb_ix_s_val').GetValue|0]|div=[THIS.GetCountry.MakeScope.Var('hb_ix_div').GetValue|0]|mk=[THIS.GetCountry.MakeScope.Var('hb_ix_px_mk').GetValue|2]"
	}}
}}
hb_ix_all = {{
{one}}}
hb_ix_init = {{
	set_variable = hb_ix_v2
	set_variable = hb_ix_open1
	set_variable = {{ name = hb_ix_sel value = {MK} }}
	set_variable = {{ name = hb_ix_amt value = 0 }}
	set_variable = {{ name = hb_ix_side value = 1 }}
{each("hb_ix_new")}	hb_ix_new = {{ K = mk }}
}}
hb_ix_new = {{
	if = {{
		limit = {{ NOT = {{ has_variable = hb_ix_px_$K$ }} }}
		set_variable = {{ name = hb_ix_lv_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_pp_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_base_$K$ value = 3000 }}
		set_variable = {{ name = hb_ix_px_$K$ value = 100 }}
		set_variable = {{ name = hb_ix_chg_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_age_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_d1_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_d2_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_d3_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_u_$K$ value = 0 }}
		set_variable = {{ name = hb_ix_cost_$K$ value = 0 }}
	}}
	set_variable = {{ name = hb_ix_d4_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_g_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_fv_$K$ value = 100 }}
	set_variable = {{ name = hb_ix_ai_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_val_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_cap_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_y_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_pc_$K$ value = 0 }}
	set_variable = {{ name = hb_ix_al_$K$ value = 0.2 }}
}}
# 合理价＝每级一年利润 ÷（利率＋7%）÷ 这一行的风险；底价三千镑，是厂房拆了卖的钱。成交价再乘市面冷热和官家抬的价
hb_ix_one = {{
	set_variable = {{ name = hb_ix_lv_$K$ value = local_var:hb_ixl_$K$ }}
	if = {{
		limit = {{ local_var:hb_ixl_$K$ >= 1 }}
		set_local_variable = {{ name = hb_x value = {{ value = local_var:hb_ixp_$K$ divide = local_var:hb_ixl_$K$ }} }}
		set_local_variable = {{ name = hb_v value = var:hb_ix_pp_$K$ }}
		if = {{	# 头三月不挂牌，只量底子
			limit = {{ var:hb_ix_age_$K$ < 3 }}
			set_variable = {{ name = hb_ix_pp_$K$ value = {{ value = local_var:hb_v multiply = var:hb_ix_age_$K$ add = local_var:hb_x divide = {{ value = var:hb_ix_age_$K$ add = 1 }} }} }}
			if = {{	# 利润撑不起底价的，等赚钱了再挂牌
				limit = {{ OR = {{ var:hb_ix_age_$K$ < 2 var:hb_ix_pp_$K$ >= 100 }} }}
				change_variable = {{ name = hb_ix_age_$K$ add = 1 }}
			}}
			set_variable = {{ name = hb_ix_base_$K$ value = {{ value = var:hb_ix_pp_$K$ multiply = $Q$ divide = local_var:hb_ixr min = 3000 multiply = var:hb_heat }} }}
		}}
		else = {{
			set_variable = {{ name = hb_ix_pp_$K$ value = {{ value = local_var:hb_v multiply = 0.85 add = {{ value = local_var:hb_x multiply = 0.15 }} }} }}
			set_local_variable = {{ name = hb_y value = var:hb_ix_px_$K$ }}
			# 四步依次换上新数，每步差多少就是这一项的账；上月剩下的零头并进市面冷热
			set_local_variable = {{ name = hb_gq value = {{ value = var:hb_ix_g_$K$ divide = 100 add = 1 multiply = 100 }} }}	# 引擎只留五位小数，先乘后除
			set_local_variable = {{ name = hb_p0 value = {{ value = local_var:hb_v multiply = $Q$ divide = var:hb_ix_r0 min = 3000 multiply = var:hb_ix_h0 multiply = local_var:hb_gq divide = var:hb_ix_base_$K$ }} }}
			set_local_variable = {{ name = hb_p1 value = {{ value = var:hb_ix_pp_$K$ multiply = $Q$ divide = var:hb_ix_r0 min = 3000 multiply = var:hb_ix_h0 multiply = local_var:hb_gq divide = var:hb_ix_base_$K$ }} }}
			set_local_variable = {{ name = hb_p2 value = {{ value = var:hb_ix_pp_$K$ multiply = $Q$ divide = local_var:hb_ixr min = 3000 multiply = var:hb_ix_h0 multiply = local_var:hb_gq divide = var:hb_ix_base_$K$ }} }}
			set_local_variable = {{ name = hb_p3 value = {{ value = var:hb_ix_pp_$K$ multiply = $Q$ divide = local_var:hb_ixr min = 3000 multiply = var:hb_heat multiply = local_var:hb_gq divide = var:hb_ix_base_$K$ }} }}
			change_variable = {{ name = hb_ix_g_$K$ multiply = 0.85 }}
			set_variable = {{ name = hb_ix_fv_$K$ value = {{ value = var:hb_ix_pp_$K$ multiply = $Q$ divide = local_var:hb_ixr min = 3000 multiply = 100 divide = var:hb_ix_base_$K$ }} }}
			set_variable = {{ name = hb_ix_px_$K$ value = {{ value = var:hb_ix_fv_$K$ multiply = var:hb_heat multiply = {{ value = var:hb_ix_g_$K$ divide = 100 add = 1 }} min = 1 }} }}
			set_variable = {{ name = hb_ix_chg_$K$ value = {{ value = var:hb_ix_px_$K$ subtract = local_var:hb_y }} }}
			set_variable = {{ name = hb_ix_d1_$K$ value = {{ value = local_var:hb_p1 subtract = local_var:hb_p0 }} }}
			set_variable = {{ name = hb_ix_d2_$K$ value = {{ value = local_var:hb_p2 subtract = local_var:hb_p1 }} }}
			set_variable = {{ name = hb_ix_d4_$K$ value = {{ value = var:hb_ix_px_$K$ subtract = local_var:hb_p3 }} }}
			set_variable = {{ name = hb_ix_d3_$K$ value = {{ value = var:hb_ix_chg_$K$ subtract = var:hb_ix_d1_$K$ subtract = var:hb_ix_d2_$K$ subtract = var:hb_ix_d4_$K$ }} }}
		}}
	}}
	if = {{
		limit = {{ var:hb_ix_u_$K$ > 0 }}
		# 分红：利润一半派给股东。每份占全行的 px÷总市值
		change_variable = {{ name = hb_ix_div add = {{ value = var:hb_ix_pp_$K$ min = 0 multiply = 217.5 divide = var:hb_ix_base_$K$ multiply = var:hb_ix_u_$K$ }} }}
	}}
	hb_ix_sum = {{ K = $K$ }}
}}
# 市值、官股、年息、涨跌几成：价一动就重算
hb_ix_sum = {{
	set_variable = {{ name = hb_ix_cap_$K$ value = {{ value = var:hb_ix_px_$K$ multiply = var:hb_ix_base_$K$ divide = 100 multiply = var:hb_ix_lv_$K$ }} }}
	set_variable = {{ name = hb_ix_val_$K$ value = {{ value = var:hb_ix_u_$K$ multiply = var:hb_ix_px_$K$ }} }}
	set_variable = {{ name = hb_ix_y_$K$ value = {{ value = var:hb_ix_pp_$K$ min = 0 multiply = 261000 divide = var:hb_ix_base_$K$ divide = var:hb_ix_px_$K$ }} }}
	set_variable = {{ name = hb_ix_pc_$K$ value = {{ value = var:hb_ix_px_$K$ subtract = var:hb_ix_chg_$K$ min = 1 }} }}
	set_variable = {{ name = hb_ix_pc_$K$ value = {{ value = var:hb_ix_chg_$K$ multiply = 100 divide = var:hb_ix_pc_$K$ }} }}
	set_variable = {{ name = hb_ix_al_$K$ value = {{ value = var:hb_ix_pc_$K$ if = {{ limit = {{ var:hb_ix_pc_$K$ < 0 }} multiply = -1 }} divide = 6 add = 0.18 max = 1 }} }}
}}
hb_ix_add = {{	# 并进大盘，按底价市值摊
	if = {{
		limit = {{ var:hb_ix_age_$K$ >= 3 var:hb_ix_lv_$K$ >= 1 }}
		set_local_variable = {{ name = hb_w value = {{ value = var:hb_ix_base_$K$ multiply = var:hb_ix_lv_$K$ divide = 1000000 }} }}
		change_local_variable = {{ name = hb_mw add = local_var:hb_w }}
{''.join(f"		change_local_variable = {{ name = hb_m_{v} add = {{ value = var:hb_ix_{v}_$K$ multiply = local_var:hb_w }} }}{chr(10)}" for v in ("px", "fv", "chg", "d1", "d2", "d3", "d4"))}		change_local_variable = {{ name = hb_m_cap add = var:hb_ix_cap_$K$ }}
		change_local_variable = {{ name = hb_m_lv add = var:hb_ix_lv_$K$ }}
		change_local_variable = {{ name = hb_m_y add = {{ value = var:hb_ix_y_$K$ multiply = var:hb_ix_cap_$K$ divide = 1000000 }} }}
	}}
	change_variable = {{ name = hb_ix_val add = var:hb_ix_val_$K$ }}
	change_variable = {{ name = hb_ix_costs add = var:hb_ix_cost_$K$ }}
}}
hb_ix_market = {{
	set_variable = {{ name = hb_ix_val value = 0 }}
	set_variable = {{ name = hb_ix_costs value = 0 }}
{''.join(f"	set_local_variable = {{ name = hb_m{v} value = 0 }}{chr(10)}" for v in ("w", "_px", "_fv", "_chg", "_d1", "_d2", "_d3", "_d4", "_cap", "_lv", "_y"))}{each("hb_ix_add")}	if = {{
		limit = {{ local_var:hb_mw > 0 }}
{''.join(f"		set_variable = {{ name = hb_ix_{v}_mk value = {{ value = local_var:hb_m_{v} divide = local_var:hb_mw }} }}{chr(10)}" for v in ("px", "fv", "chg", "d1", "d2", "d3", "d4"))}		set_variable = {{ name = hb_ix_cap_mk value = local_var:hb_m_cap }}
		set_variable = {{ name = hb_ix_lv_mk value = local_var:hb_m_lv }}
		set_variable = {{ name = hb_ix_y_mk value = {{ value = local_var:hb_m_y multiply = 1000000 divide = {{ value = local_var:hb_m_cap min = 1 }} }} }}
		set_variable = {{ name = hb_ix_pc_mk value = {{ value = var:hb_ix_px_mk subtract = var:hb_ix_chg_mk min = 1 }} }}
		set_variable = {{ name = hb_ix_pc_mk value = {{ value = var:hb_ix_chg_mk multiply = 100 divide = var:hb_ix_pc_mk }} }}
		set_variable = {{ name = hb_ix_age_mk value = 3 }}
	}}
	set_variable = {{ name = hb_ix_val_mk value = var:hb_ix_val }}
	set_variable = {{ name = hb_ix_cost_mk value = var:hb_ix_costs }}
}}
hb_ix_hist = {{	# 走势：往后挪一格
{shift("hb_ix_h{}_$K$")}{shift("hb_ix_f{}_$K$")}	set_variable = {{ name = hb_ix_h1_$K$ value = var:hb_ix_px_$K$ }}
	set_variable = {{ name = hb_ix_f1_$K$ value = var:hb_ix_fv_$K$ }}
}}
hb_ix_line = {{	# 算折线：$C$ 是图的代号，m 大盘 s 选中的
	set_local_variable = {{ name = hb_hi value = {{ value = var:hb_ix_px_$K$ min = var:hb_ix_fv_$K$ }} }}
	set_local_variable = {{ name = hb_lo value = {{ value = var:hb_ix_px_$K$ max = var:hb_ix_fv_$K$ }} }}
{span}	set_local_variable = {{ name = hb_hi value = {{ value = local_var:hb_hi multiply = 1.02 }} }}
	set_local_variable = {{ name = hb_lo value = {{ value = local_var:hb_lo multiply = 0.98 }} }}
	set_local_variable = {{ name = hb_rg value = {{ value = local_var:hb_hi subtract = local_var:hb_lo min = 1 }} }}
	set_variable = {{ name = hb_ix_$C$hi value = local_var:hb_hi }}
	set_variable = {{ name = hb_ix_$C$lo value = local_var:hb_lo }}
	set_variable = {{ name = hb_ix_$C$md value = {{ value = local_var:hb_hi add = local_var:hb_lo divide = 2 }} }}
	set_variable = {{ name = hb_ix_$C$dot value = {{ value = var:hb_ix_px_$K$ subtract = local_var:hb_lo divide = local_var:hb_rg }} }}
	set_variable = {{ name = hb_ix_$C$up value = 0 }}
	if = {{
		limit = {{ has_variable = hb_ix_h{H}_$K$ var:hb_ix_px_$K$ >= var:hb_ix_h{H}_$K$ }}
		set_variable = {{ name = hb_ix_$C$up value = 1 }}
	}}
	else_if = {{
		limit = {{ NOT = {{ has_variable = hb_ix_h{H}_$K$ }} var:hb_ix_px_$K$ >= 100 }}
		set_variable = {{ name = hb_ix_$C$up value = 1 }}
	}}
{seg}}}
hb_ix_copy = {{
	hb_ix_line = {{ K = $K$ C = s }}
{''.join(f"	set_variable = {{ name = hb_ix_s_{v} value = var:hb_ix_{v}_$K$ }}{chr(10)}" for v in ("px", "fv", "chg", "pc", "d1", "d2", "d3", "d4", "lv", "age", "cost", "val", "cap", "y", "ai", "g"))}	set_variable = {{ name = hb_ix_s_old value = {{ value = var:hb_ix_px_$K$ subtract = var:hb_ix_chg_$K$ }} }}
	set_variable = {{ name = hb_ix_s_ex value = {{ value = var:hb_ix_px_$K$ divide = {{ value = var:hb_ix_fv_$K$ min = 1 }} subtract = 1 multiply = 100 }} }}
}}
hb_ix_show = {{
	if = {{
		limit = {{ var:hb_ix_sel = {MK} }}
		hb_ix_copy = {{ K = mk }}
	}}
	else = {{
{ind(sel("hb_ix_copy"))}	}}
	set_variable = {{ name = hb_ix_s_au value = 0 }}
{''.join(f"	if = {{{chr(10)}		limit = {{ var:hb_ix_s_ai = {i} }}{chr(10)}		set_variable = {{ name = hb_ix_s_au value = {v} }}{chr(10)}	}}{chr(10)}" for i, v in enumerate(AUTO) if v)}	# 四条缘由的长短：占最大一条的几成，最少按 4% 算
	set_local_variable = {{ name = hb_w value = 4 }}
{''.join(f"	set_variable = {{ name = hb_ix_s_q{i} value = {{ value = var:hb_ix_s_d{i} multiply = 100 divide = {{ value = var:hb_ix_s_old min = 1 }} }} }}{chr(10)}	set_local_variable = {{ name = hb_w value = {{ value = local_var:hb_w min = var:hb_ix_s_q{i} min = {{ value = var:hb_ix_s_q{i} multiply = -1 }} }} }}{chr(10)}" for i in (1, 2, 3, 4))}{''.join(f"	set_variable = {{ name = hb_ix_s_bp{i} value = {{ value = var:hb_ix_s_q{i} divide = local_var:hb_w min = 0 }} }}{chr(10)}	set_variable = {{ name = hb_ix_s_bn{i} value = {{ value = var:hb_ix_s_q{i} divide = local_var:hb_w max = 0 add = 1 }} }}{chr(10)}" for i in (1, 2, 3, 4))}	hb_ix_calc = yes
}}
# 下单的预算：最多能下多少、抬多少价、多花多少、之后占几成
hb_ix_calc = {{
	set_variable = {{ name = hb_ix_cash value = gold_reserves }}
	set_variable = {{ name = hb_ix_o_max value = {{ value = gold_reserves multiply = 0.93 max = {{ value = var:hb_ix_s_cap multiply = 0.2 subtract = var:hb_ix_s_val }} min = 0 }} }}
	if = {{
		limit = {{ var:hb_ix_side < 0 }}
		set_variable = {{ name = hb_ix_o_max value = {{ value = investment_pool max = var:hb_ix_s_val min = 0 }} }}
	}}
	if = {{	# 没挂牌的不能买卖
		limit = {{ var:hb_ix_s_age < 3 }}
		set_variable = {{ name = hb_ix_o_max value = 0 }}
	}}
	set_variable = {{ name = hb_ix_amt value = {{ value = var:hb_ix_amt max = var:hb_ix_o_max min = 0 }} }}
	set_variable = {{ name = hb_ix_o_pct value = {{ value = var:hb_ix_amt divide = {{ value = var:hb_ix_o_max min = 1 }} }} }}
	set_variable = {{ name = hb_ix_o_imp value = {{ value = var:hb_ix_amt multiply = 60 divide = {{ value = var:hb_ix_s_cap min = 1 }} max = 40 }} }}
	set_variable = {{ name = hb_ix_o_slip value = {{ value = var:hb_ix_amt multiply = var:hb_ix_o_imp divide = 200 }} }}
	set_variable = {{ name = hb_ix_o_fee value = {{ value = var:hb_ix_amt multiply = 0.01 }} }}
	set_variable = {{ name = hb_ix_o_div value = {{ value = var:hb_ix_amt multiply = var:hb_ix_s_y divide = 1200 }} }}
	set_variable = {{ name = hb_ix_o_left value = {{ value = gold_reserves add = {{ value = var:hb_ix_amt multiply = var:hb_ix_side multiply = -1 }} subtract = var:hb_ix_o_slip subtract = var:hb_ix_o_fee }} }}
	set_variable = {{ name = hb_ix_o_sh value = {{ value = var:hb_ix_amt multiply = var:hb_ix_side add = var:hb_ix_s_val multiply = 100 divide = {{ value = var:hb_ix_s_cap min = 1 }} }} }}
}}
# 一行成交：local hb_x 数目 hb_im 抬压百分之几 hb_ex 外加的钱（抬价多花＋经纪）
hb_ix_buy_k = {{
	change_variable = {{ name = hb_ix_u_$K$ add = {{ value = local_var:hb_xk divide = var:hb_ix_px_$K$ }} }}
	change_variable = {{ name = hb_ix_cost_$K$ add = {{ value = local_var:hb_ex multiply = local_var:hb_xk divide = local_var:hb_x add = local_var:hb_xk }} }}
	hb_ix_push_k = {{ K = $K$ }}
}}
hb_ix_sell_k = {{	# 本钱照卖掉的份数减
	change_variable = {{ name = hb_ix_cost_$K$ multiply = {{ value = 1 subtract = {{ value = local_var:hb_xk divide = {{ value = var:hb_ix_val_$K$ min = 1 }} max = 1 }} }} }}
	change_variable = {{ name = hb_ix_u_$K$ subtract = {{ value = local_var:hb_xk divide = var:hb_ix_px_$K$ }} }}
	clamp_variable = {{ name = hb_ix_u_$K$ min = 0 max = 1000000000 }}
	hb_ix_push_k = {{ K = $K$ }}
}}
hb_ix_push_k = {{	# 官家买卖当场动价
	set_local_variable = {{ name = hb_y value = {{ value = var:hb_ix_px_$K$ multiply = local_var:hb_im divide = 100 }} }}
	change_variable = {{ name = hb_ix_g_$K$ add = {{ value = var:hb_ix_g_$K$ divide = 100 add = 1 multiply = local_var:hb_im }} }}
	change_variable = {{ name = hb_ix_px_$K$ add = local_var:hb_y }}
	change_variable = {{ name = hb_ix_chg_$K$ add = local_var:hb_y }}
	change_variable = {{ name = hb_ix_d4_$K$ add = local_var:hb_y }}
	if = {{
		limit = {{ has_variable = hb_ix_h1_$K$ }}
		set_variable = {{ name = hb_ix_h1_$K$ value = var:hb_ix_px_$K$ }}
	}}
	hb_ix_sum = {{ K = $K$ }}
}}
hb_ix_mk_buy = {{	# 买大盘：按市值摊到各行
	if = {{
		limit = {{ var:hb_ix_age_$K$ >= 3 var:hb_ix_lv_$K$ >= 1 }}
		set_local_variable = {{ name = hb_xk value = {{ value = var:hb_ix_cap_$K$ divide = local_var:hb_capm multiply = local_var:hb_x }} }}
		hb_ix_buy_k = {{ K = $K$ }}
	}}
}}
hb_ix_mk_sell = {{
	if = {{
		limit = {{ var:hb_ix_val_$K$ > 0 }}
		set_local_variable = {{ name = hb_xk value = {{ value = var:hb_ix_val_$K$ divide = local_var:hb_capm multiply = local_var:hb_x }} }}
		hb_ix_sell_k = {{ K = $K$ }}
	}}
}}
hb_ix_one_buy = {{
	set_local_variable = {{ name = hb_xk value = local_var:hb_x }}
	hb_ix_buy_k = {{ K = $K$ }}
}}
hb_ix_one_sell = {{
	set_local_variable = {{ name = hb_xk value = local_var:hb_x }}
	hb_ix_sell_k = {{ K = $K$ }}
}}
hb_ix_push = {{
	change_variable = {{ name = hb_shock_heat add = {{ value = local_var:hb_x divide = {{ value = var:hb_mk_cap min = 100000 }} min = -0.2 max = 0.2 }} }}
}}
hb_act_ix_do = {{
	if = {{
		limit = {{ hb_can_ix_do = yes }}
		set_local_variable = {{ name = hb_x value = var:hb_ix_amt }}
		set_local_variable = {{ name = hb_ex value = {{ value = var:hb_ix_o_slip add = var:hb_ix_o_fee }} }}
		set_local_variable = {{ name = hb_im value = {{ value = var:hb_ix_o_imp multiply = var:hb_ix_side }} }}
		if = {{
			limit = {{ var:hb_ix_side > 0 }}
			add_treasury = {{ value = local_var:hb_x add = local_var:hb_ex multiply = -1 }}
			add_investment_pool = {{ value = local_var:hb_x add = local_var:hb_ex }}
			if = {{
				limit = {{ var:hb_ix_sel = {MK} }}
				set_local_variable = {{ name = hb_capm value = {{ value = var:hb_ix_cap_mk min = 1 }} }}
{ind(each("hb_ix_mk_buy"), 3)}			}}
			else = {{
{ind(sel("hb_ix_one_buy"), 3)}			}}
		}}
		else = {{
			add_treasury = {{ value = local_var:hb_x subtract = local_var:hb_ex }}
			add_investment_pool = {{ value = local_var:hb_ex subtract = local_var:hb_x }}
			if = {{
				limit = {{ var:hb_ix_sel = {MK} }}
				set_local_variable = {{ name = hb_capm value = {{ value = var:hb_ix_val min = 1 }} }}
{ind(each("hb_ix_mk_sell"), 3)}			}}
			else = {{
{ind(sel("hb_ix_one_sell"), 3)}			}}
			set_local_variable = {{ name = hb_x value = {{ value = local_var:hb_x multiply = -1 }} }}
		}}
		hb_ix_push = yes
		set_variable = {{ name = hb_ix_amt value = 0 }}
		hb_ix_market = yes
		if = {{
			limit = {{ has_variable = hb_ix_h1_mk }}
			set_variable = {{ name = hb_ix_h1_mk value = var:hb_ix_px_mk }}
			hb_ix_line = {{ K = mk C = m }}
		}}
		hb_ix_show = yes
	}}
}}
# 每月自动买：国库留得住两成才买，不过市值两成
hb_ix_auto = {{
{each("hb_ix_auto_k")}	if = {{
		limit = {{ has_local_variable = hb_auto }}
		hb_ix_market = yes
	}}
}}
hb_ix_auto_k = {{
	if = {{
		limit = {{ var:hb_ix_ai_$K$ > 0 var:hb_ix_age_$K$ >= 3 hb_has_exchange = yes }}
		set_local_variable = {{ name = hb_x value = 0 }}
{''.join(f"		if = {{{chr(10)}			limit = {{ var:hb_ix_ai_$K$ = {i} }}{chr(10)}			set_local_variable = {{ name = hb_x value = {v} }}{chr(10)}		}}{chr(10)}" for i, v in enumerate(AUTO) if v)}		if = {{
			limit = {{
				gold_reserves >= {{ value = local_var:hb_x multiply = 5 }}
				var:hb_ix_cap_$K$ >= {{ value = var:hb_ix_val_$K$ add = local_var:hb_x multiply = 5 }}
			}}
			set_local_variable = hb_auto
			set_local_variable = {{ name = hb_im value = {{ value = local_var:hb_x multiply = 60 divide = {{ value = var:hb_ix_cap_$K$ min = 1 }} max = 40 }} }}
			set_local_variable = {{ name = hb_ex value = {{ value = local_var:hb_im divide = 200 add = 0.01 multiply = local_var:hb_x }} }}
			add_treasury = {{ value = local_var:hb_x add = local_var:hb_ex multiply = -1 }}
			add_investment_pool = {{ value = local_var:hb_x add = local_var:hb_ex }}
			hb_ix_one_buy = {{ K = $K$ }}
		}}
	}}
}}
# 界面上点的
hb_ix_ui_pick = {{
	set_variable = {{ name = hb_ix_sel value = scope:v }}
	set_variable = {{ name = hb_ix_amt value = 0 }}
	set_variable = {{ name = hb_ix_side value = 1 }}
	hb_ix_show = yes
}}
hb_ix_ui_side = {{
	set_variable = {{ name = hb_ix_side value = scope:v }}
	set_variable = {{ name = hb_ix_amt value = 0 }}
	hb_ix_calc = yes
}}
hb_ix_ui_pct = {{
	set_variable = {{ name = hb_ix_amt value = {{ value = var:hb_ix_o_max multiply = scope:v divide = 100 }} }}
	hb_ix_calc = yes
}}
hb_ix_ui_add = {{
	change_variable = {{ name = hb_ix_amt add = scope:v }}
	hb_ix_calc = yes
}}
hb_act_ix_auto = {{
	change_variable = {{ name = hb_ix_s_ai add = scope:v }}
	clamp_variable = {{ name = hb_ix_s_ai min = 0 max = {len(AUTO) - 1} }}
{sel("hb_ix_ai_k")}	hb_ix_show = yes
}}
hb_ix_ai_k = {{ set_variable = {{ name = hb_ix_ai_$K$ value = var:hb_ix_s_ai }} }}"""


def main() -> None:
    write("common/scripted_effects/hb_exch.txt", effects())
    tr = lambda n, c: f"\tcustom_tooltip = {{\n\t\ttext = hb_tt_ix_{n}\n\t\t{c}\n\t}}\n"
    write("common/scripted_triggers/hb_exch.txt", "# 由 tools/hubu_exch_gen.py 生成\nhb_can_ix_do = {\n\thas_variable = hb_ix_o_max\n" + tr("house", "hb_has_exchange = yes") + tr("list", "var:hb_ix_s_age >= 3")
          + tr("amt", "var:hb_ix_amt >= 1") + tr("cash", "OR = { var:hb_ix_side < 0 var:hb_ix_o_left >= 0 }") + "}\n")
    eff = lambda n: ("hb_act_ix_" if n in ("do", "auto") else "hb_ix_ui_") + n
    sg = lambda n, can: f"hb_ui_ix_{n} = {{\n\tscope = country\n\tis_shown = {{ is_player = yes }}\n\tis_valid = {{ {can} }}\n\teffect = {{ {eff(n)} = yes }}\n}}\n"
    write("common/scripted_guis/hb_exch.txt", "# 由 tools/hubu_exch_gen.py 生成。scope:v 是界面递进来的数\n" + "".join(sg(n, "has_variable = hb_ix_v2") for n in ("pick", "side", "pct", "add"))
          + sg("auto", f"has_variable = hb_ix_v2 hb_has_exchange = yes NOT = {{ var:hb_ix_sel = {MK} }}") + sg("do", "hb_can_ix_do = yes"))
    write("common/customizable_localization/hb_exch.txt", "# 由 tools/hubu_exch_gen.py 生成\nhb_v_ix = {\n\ttype = country\n" + "".join(
        f"\ttext = {{ trigger = {{ has_variable = hb_ix_sel var:hb_ix_sel = {n} }} localization_key = HB_IX_N_{i[0]} }}\n" for n, i in enumerate(ALL, 1))
        + "\ttext = { localization_key = HB_IX_MK fallback = yes }\n}\nhb_v_ix_g = {\n\ttype = country\n" + "".join(
        f"\ttext = {{ trigger = {{ has_variable = hb_ix_sel var:hb_ix_sel >= {a} var:hb_ix_sel <= {b} }} localization_key = HB_IX_G_{g} }}\n" for g, (a, b) in enumerate(spans()))
        + "\ttext = { localization_key = HB_IX_ALL fallback = yes }\n}\nhb_v_ix_ex = {\n\ttype = country\n"
          "\ttext = { trigger = { has_variable = hb_ix_s_ex var:hb_ix_s_ex >= 3 } localization_key = HB_IX_EX_UP }\n"
          "\ttext = { trigger = { has_variable = hb_ix_s_ex var:hb_ix_s_ex <= -3 } localization_key = HB_IX_EX_DN }\n\ttext = { localization_key = HB_IX_EX_0 fallback = yes }\n}\n")
    V = lambda v, f="0": f"[GetPlayer.MakeScope.Var('hb_ix_s_{v}').GetValue|{f}]"
    N = lambda v, f="0": f"[GetPlayer.MakeScope.Var('hb_ix_{v}').GetValue|{f}]"
    ok, _ = sgui("hb_ui_ix_do")
    why = f"[AddTextIf(Not({ok}), GetScriptedGui('hb_ui_ix_do').IsValidTooltip(GuiScope.SetRoot(GetPlayer.MakeScope).End))]"
    loc = {"HB_IX_NAME": "交易所", "HB_IX_TT": "各行指数，买卖官股", "HB_IX_MK": "大盘", "HB_IX_ALL": "全部行业",
           "HB_IX_T_0": "行业指数", "HB_IX_T_1": "公司股", "HB_IX_T_2": "官股账本", "HB_IX_FLIP_0": "红涨绿跌", "HB_IX_FLIP_1": "绿涨红跌", "HB_IX_FLIP_TT": "换一换红绿",
           "HB_IX_DAY": "今日", "HB_IX_CASH": "国库现银", "HB_IX_RATE": "市面利率", "HB_IX_HOLD": "官股现值", "HB_IX_BUYMK": "买大盘", "HB_IX_BUYMK_TT": "按市值摊到各行",
           "HB_IX_AGO": "两年前", "HB_IX_NOW": "今日", "HB_IX_CAP": f"[GetPlayer.GetCustom('hb_v_ix_g')] · 市值 @money!{V('cap', 'D')}",
           "HB_IX_CAP_TT": f"{V('lv')} 级，每级 @money![GetPlayer.MakeScope.Var('hb_ix_s_cap').GetValue|D] 合计",
           "HB_IX_FAIR": f"虚线是该值的价。眼下[GetPlayer.GetCustom('hb_v_ix_ex')]，年息 {V('y', '1')}%",
           "HB_SG_U": "+", "HB_SG_D": "-",
           "HB_IX_FAIR_TT": f"该值 {V('fv', '1')}：一年利润 ÷（市面利率 + 7%），越险的行打折越狠\\n成交 {V('px', '1')}\\n分红是利润的一半",
           "HB_IX_EX_UP": f"贵了 {V('ex', '0')}%", "HB_IX_EX_DN": f"便宜 [Negate_CFixedPoint(GetPlayer.MakeScope.Var('hb_ix_s_ex').GetValue)|0]%", "HB_IX_EX_0": "价钱公道",
           "HB_IX_S_PX_TT": f"上月 {V('old', '1')}\\n利润 {V('d1', '+=1')}\\n利率 {V('d2', '+=1')}\\n市面冷热 {V('d3', '+=1')}\\n官家买卖 {V('d4', '+=1')}\\n本月 {V('px', '1')}",
           "HB_IX_W_1": "利润", "HB_IX_W_2": "利率", "HB_IX_W_3": "市面冷热", "HB_IX_W_4": "官家买卖",
           "HB_IX_BUY": "买入", "HB_IX_SELL": "卖出", "HB_IX_HAVE": f"手里 @money!{V('val', 'D')}", "HB_IX_AMT": "数目", "HB_IX_SLIDE_TT": f"最多 @money!{N('o_max', 'D')}。官股不过市值两成",
           "HB_IX_A_1": "+1万", "HB_IX_A_2": "+10万", "HB_IX_A_3": "+100万", "HB_IX_A_4": "全部", "HB_IX_A_5": "清零",
           "HB_IX_O_LEFT": "国库剩下", "HB_IX_O_IMP_1": "这一单会把价抬高", "HB_IX_O_IMP_2": "这一单会把价压低", "HB_IX_O_SLIP_1": "多花在抬价上的", "HB_IX_O_SLIP_2": "贱卖折掉的", "HB_IX_O_FEE": "经纪抽",
           "HB_IX_O_DIV_1": "每月多分红", "HB_IX_O_DIV_2": "每月少分红", "HB_IX_O_SH": "朝廷占股",
           "HB_IX_DO_0": "先定个数目", "HB_IX_DO_1": f"买入 @money!{N('amt', 'D')}", "HB_IX_DO_2": f"卖出 @money!{N('amt', 'D')}", "HB_IX_DO_TT": "买：国库出现银，抬价多花的归卖股的人。卖：吃亏：持股的人，股价压低" + why,
           "HB_IX_AUTO": "每月自动买", "HB_IX_AUTO_0": "不买", "HB_IX_AUTO_TT": "国库现银不到五倍就停一月。吃亏：国库，月月出钱，价也越抬越高",
           "HB_IX_C_NAME": "公司", "HB_IX_C_PX": "股价", "HB_IX_C_CHG": "本月", "HB_IX_C_PPL": "每人年利", "HB_IX_C_NONE": "还没有公司", "HB_IX_C_OFF": "未上市",
           "HB_IX_L_NAME": "名目", "HB_IX_L_VAL": "现值", "HB_IX_L_GAIN": "赚亏", "HB_IX_L_SH": "年息", "HB_IX_L_AUTO": "自动买", "HB_IX_L_COST": "本钱", "HB_IX_L_DIV": "上月分红", "HB_IX_L_NONE": "还没有官股",
           "HB_IX_HOLD_B": "持", "HB_TRI_U": "▲", "HB_TRI_D": "▼",
           "hb_tt_ix_house": "要有交易所", "hb_tt_ix_list": "已挂牌（新行业头三个月不挂）", "hb_tt_ix_amt": "先定个数目", "hb_tt_ix_cash": "国库够付"}
    for g, _ in enumerate(IND):
        loc[f"HB_IX_G_{g}"] = IND[g][0]
        loc[f"HB_IX_V_{g}"] = "\\n".join(IND[g][0])
    for i in ALL:
        loc[f"HB_IX_N_{i[0]}"] = i[1]
        k = i[0]
        loc[f"HB_IX_TT_{k}"] = (f"{i[1]}　{N(f'lv_{k}')} 级\\n上月 [Subtract_CFixedPoint(GetPlayer.MakeScope.Var('hb_ix_px_{k}').GetValue, GetPlayer.MakeScope.Var('hb_ix_chg_{k}').GetValue)|1]\\n利润 {N(f'd1_{k}', '+=1')}\\n利率 {N(f'd2_{k}', '+=1')}"
                                f"\\n市面冷热 {N(f'd3_{k}', '+=1')}\\n官家买卖 {N(f'd4_{k}', '+=1')}\\n本月 {N(f'px_{k}', '1')}")
    write("localization/simp_chinese/hb_exch_l_simp_chinese.yml", "l_simp_chinese:\n" + "".join(f' {k}: "{v}"\n' for k, v in loc.items()))
    write("gui/hubu_exch.gui", gui())
    write("gui/scripted_widgets/hubu_exch.txt", "gui/hubu_exch.gui = hb_ix_entry\ngui/hubu_exch.gui = hb_ix_window")


def spans():
    n = 1
    for _, g in IND:
        yield n, n + len(g) - 1
        n += len(g)


FLIP = "GetVariableSystem.Exists('hb_ix_flip')"
red = lambda up: f"Or(And({up}, Not({FLIP})), And(Not({up}), {FLIP}))"


def updn(up: str, f) -> str:
    """涨跌两色各画一份，按开关显一份。f(颜色后缀, 显示条件)"""
    return f("up", red(up)) + f("dn", f"Not({red(up)})")


def pct(x, y, w, h, v, al="left", size=0, **kw) -> str:
    """▲▼加百分数。"""
    up = cmp("ge", v, 0)
    s = ""
    for c, vis in (("up", red(up)), ("dn", f"Not({red(up)})")):
        col = "#N" if c == "up" else "#P"
        body = f"{col} [SelectLocalization({up}, 'HB_TRI_U', 'HB_TRI_D')][Max_CFixedPoint(GetPlayer.MakeScope.Var('{v}').GetValue, Negate_CFixedPoint(GetPlayer.MakeScope.Var('{v}').GetValue))|1]%#!"
        s += txt(x, y, w, h, body, al, size=size, visible=f'"[{vis}]"', alwaystransparent="yes", **kw)
    return s


def tile(n, k, icon, x, y) -> str:
    v = lambda a: f"hb_ix_{a}_{k}"
    on, act = cmp("ge", v("age"), 3), sgui("hb_ui_ix_pick", val=n)[1]
    up, G = cmp("ge", v("chg"), 0), "alwaystransparent"
    s = nine(0, 0, 88, 86, "cell", 4, alwaystransparent="yes")
    s += "".join(img(1, 1, 86, 84, c, visible=f'"[{both(on, vis)}]"', alpha=num(v("al")), alwaystransparent="yes") for c, vis in (("up", red(up)), ("dn", f"Not({red(up)})")))
    s += img(6, 6, 30, 30, f"gfx/interface/icons/goods_icons/{icon}.dds", alwaystransparent="yes") + txt(38, 6, 48, 30, f"HB_IX_N_{k}", size=14, alwaystransparent="yes", fontsize_min=10)
    s += f'widget = {{ visible = "[{on}]" size = {{ 88 86 }} alwaystransparent = yes\n' + ind(txt(8, 36, 60, 24, var(v("px")), fmt="#variable", size=20, alwaystransparent="yes") + pct(8, 60, 62, 20, v("pc"), size=13)) + "}\n"
    s += txt(8, 40, 70, 30, "—", visible=f'"[Not({on})]"', alpha=0.4, alwaystransparent="yes")
    s += f'widget = {{ visible = "[{cmp("gt", v("u"), 0)}]" position = {{ 64 61 }} size = {{ 20 20 }} alwaystransparent = yes\n' + ind(img(0, 0, 20, 20, "gold_flat") + txt(0, 0, 20, 20, "HB_IX_HOLD_B", "hcenter", size=13, fontcolor="{ 0.11 0.08 0.04 1 }")) + "}\n"
    s += nine(-1, -1, 90, 88, "gold", 8, visible=f'"[{cmp("eq", "hb_ix_sel", n)}]"', alwaystransparent="yes")
    s += hit(88, 86, act, f"HB_IX_TT_{k}")
    return box(x, y, 88, 86, s)


def hit(w, h, act, tip="") -> str:
    return (f'button = {{ size = {{ {w} {h} }} texture = "{T}glow.dds" alpha = 0 effectname = "NoHighlight" onclick = "[{act}]"' + (f' using = tooltip_ne tooltip = "{tip}"' if tip else "")
            + ' state = { name = _mouse_hierarchy_enter alpha = 0.12 duration = 0.1 } state = { name = _mouse_hierarchy_leave alpha = 0 duration = 0.1 } }\n')


def chart(x, y, w, h, c) -> str:
    """走势：横线三条、价线带底色、该值的价虚线、末端一个点。c 是图的代号"""
    up = cmp("ge", f"hb_ix_{c}up", 1)
    s = "".join(img(0, round((h - 1) * i / 2), w, 1, "rule") for i in (0, 1, 2))
    R = lambda i: H - 1 - i  # 左边是旧的
    seen = lambda i: cmp("gt", f"hb_ix_{c}s{R(i)}", 0)
    for t, vis in (("ln_up", red(up)), ("ln_dn", f"Not({red(up)})")):
        s += f'widget = {{ visible = "[{vis}]" size = {{ {w} {h} }} alwaystransparent = yes\n' + ind(line(0, 0, w, h, H - 1, lambda i: f"hb_ix_{c}c{R(i)}", lambda i: f"hb_ix_{c}s{R(i)}", t, vis=seen)) + "}\n"
    s += line(0, 0, w, h, H - 1, lambda i: f"hb_ix_{c}g{R(i)}", lambda i: f"hb_ix_{c}t{R(i)}", "ln_gold", vis=seen)
    s += "".join(txt(w + 6, yy, 40, 18, var(f"hb_ix_{c}{v}"), size=13, alpha=0.7) for v, yy in (("hi", -6), ("md", h // 2 - 9), ("lo", h - 12)))
    s += txt(0, h + 1, 80, 18, "HB_IX_AGO", size=13, alpha=0.7) + txt(w - 80, h + 1, 80, 18, "HB_IX_NOW", "right", size=13, alpha=0.7)
    return box(x, y, w + 46, h + 20, s)


def wall() -> str:
    s = nine(0, 0, 806, 125, "pit", 4)
    s += txt(16, 14, 80, 20, "HB_IX_MK", size=13, alpha=0.7) + txt(16, 34, 110, 48, var("hb_ix_px_mk"), fmt="#variable", size=42) + pct(16, 88, 60, 24, "hb_ix_pc_mk", size=15)
    s += btn(98, 80, 76, 32, "HB_IX_BUYMK", "HB_IX_BUYMK_TT", sgui("hb_ui_ix_pick", val=MK)[1], on=cmp("eq", "hb_ix_sel", MK), size=14)
    s += chart(250, 20, 483, 72, "m")
    n, y = 1, 137
    for g, (_, l) in enumerate(IND):
        s += nine(0, y, 52, 86, "slab", 4) + img(1, y + 1, 50, 84, "bar", alpha=0.9) + txt(0, y, 52, 86, f"HB_IX_V_{g}", "hcenter", fmt="#b", size=16, multiline="yes")
        for j, i in enumerate(l):
            s += tile(n, i[0], i[2], 60 + j * 94 - (1 if j else 0), y)
            n += 1
        y += 94
    return s


def right() -> str:
    S = "hb_ix_s_"
    s = nine(0, 0, 420, 812, "pit", 4)
    s += img(16, 16, 52, 52, "gfx/interface/icons/goods_icons/gold.dds", visible=f'"[{cmp("eq", "hb_ix_sel", MK)}]"')
    s += "".join(img(16, 16, 52, 52, f"gfx/interface/icons/goods_icons/{i[2]}.dds", visible=f'"[{cmp("eq", "hb_ix_sel", n)}]"') for n, i in enumerate(ALL, 1))
    s += txt(80, 18, 180, 26, "[GetPlayer.GetCustom('hb_v_ix')]", fmt="#header", size=18) + txt(80, 44, 220, 22, "HB_IX_CAP", size=14, alpha=0.8)
    s += box(280, 10, 124, 62, txt(0, 4, 124, 36, var(S + "px"), "right", "#variable", 32) + pct(0, 42, 124, 20, S + "pc", "right", 15), "HB_IX_S_PX_TT")
    s += chart(15, 88, 345, 148, "s")
    s += box(16, 262, 388, 22, txt(0, 0, 388, 22, "HB_IX_FAIR", size=13, alpha=0.8), "HB_IX_FAIR_TT")
    for i in (1, 2, 3, 4):
        y, up = 262 + 25 * i, cmp("ge", f"{S}q{i}", -0.05)
        s += txt(16, y, 90, 24, f"HB_IX_W_{i}", size=14) + img(219, y + 5, 1, 14, "stone")
        for c, vis in (("up_ink", red(up)), ("dn_ink", f"Not({red(up)})")):
            # 左半条从中线往左长：先铺满颜色，再从左边盖回底色
            b = f'icon = {{ size = {{ 98 12 }} texture = "{T}{c}.dds" alwaystransparent = yes }}\n' + prog(0, 98, f"{S}bn{i}", "pit_flat")
            s += f'widget = {{ visible = "[{vis}]" position = {{ 120 {y + 6} }} size = {{ 200 12 }} alwaystransparent = yes\n' + ind(b + prog(100, 98, f"{S}bp{i}", c)) + "}\n"
        s += box(330, y, 74, 24, "".join(txt(0, 0, 74, 24, f"{q} [SelectLocalization({up}, 'HB_SG_U', 'HB_SG_D')][Max_CFixedPoint(GetPlayer.MakeScope.Var('{S}q{i}').GetValue, Negate_CFixedPoint(GetPlayer.MakeScope.Var('{S}q{i}').GetValue))|1]%#!", "right", size=14, visible=f'"[{vis}]"') for q, vis in (("#N", red(up)), ("#P", f"Not({red(up)})"))))
    buy = cmp("gt", "hb_ix_side", 0)
    s += btn(16, 396, 190, 40, "HB_IX_BUY", "", sgui("hb_ui_ix_side", val=1)[1], on=buy)
    s += btn(212, 396, 192, 40, "HB_IX_SELL", "HB_IX_HAVE", sgui("hb_ui_ix_side", val=-1)[1], ok=cmp("ge", S + "val", 1), on=f"Not({buy})")
    s += txt(16, 446, 100, 32, "HB_IX_AMT", size=15) + txt(120, 442, 284, 36, "@money!" + var("hb_ix_amt", "D"), "right", "#variable", 26)
    s += slider(20, 482, 380, num("hb_ix_o_pct"), lambda v: sgui("hb_ui_ix_pct", val=v)[1], "HB_IX_SLIDE_TT", kind="gold")
    for j, (n, e) in enumerate((("add", 10000), ("add", 100000), ("add", 1000000), ("pct", 100), ("pct", 0))):
        s += btn(16 + 78 * j, 514, 73, 38, f"HB_IX_A_{j + 1}", "", sgui(f"hb_ui_ix_{n}", val=e)[1], size=14)
    y = 562
    side2 = lambda a: "".join(txt(0, 0, 220, 27, f"HB_IX_O_{a}_{i}", size=14, visible=f'"[{v}]"') for i, v in ((1, buy), (2, f"Not({buy})")))
    for lab, val in ((txt(0, 0, 220, 27, "HB_IX_O_LEFT", size=14), "@money!" + var("hb_ix_o_left", "D")), (side2("IMP"), var("hb_ix_o_imp", "1") + "%"), (side2("SLIP"), "@money!" + var("hb_ix_o_slip", "D")),
                     (txt(0, 0, 220, 27, "HB_IX_O_FEE", size=14), "@money!" + var("hb_ix_o_fee", "D")), (side2("DIV"), "@money!" + var("hb_ix_o_div", "D")), (txt(0, 0, 220, 27, "HB_IX_O_SH", size=14), var("hb_ix_o_sh", "1") + "%")):
        s += box(16, y, 388, 27, img(0, 0, 388, 1, "rule") + lab + txt(200, 0, 188, 27, val, "right", "#variable", 14))
        y += 24
    ok, act = sgui("hb_ui_ix_do")
    zero = cmp("lt", "hb_ix_amt", 1)
    lab = "".join(txt(0, 0, 388, 42, f"HB_IX_DO_{i}", "hcenter", size=17, visible=f'"[{v}]"', alwaystransparent="yes") for i, v in ((0, zero), (1, both(f"Not({zero})", buy)), (2, both(f"Not({zero})", f"Not({buy})"))))
    s += btn(16, 708, 388, 42, "", "HB_IX_DO_TT", act, ok=ok, kind="go", inner=lab)
    return s


def prog(x, w, v, t) -> str:
    return (f'progressbar = {{ position = {{ {x} 0 }} size = {{ {w} 12 }} direction = horizontal min = 0 max = 1 value = {num(v)} skip_initial_animation = yes alwaystransparent = yes '
            f'noprogresstexture = "gfx/interface/icons/generic_icons/transparent.dds" progresstexture = "{T}{t}.dds" }}\n')


def auto(x, y) -> str:
    """每月自动买，右栏最底下一条。"""
    s = img(16, 0, 388, 1, "bronze") + txt(16, 0, 140, 56, "HB_IX_AUTO", size=15)
    o, a = sgui("hb_ui_ix_auto", val=-1)
    _, b = sgui("hb_ui_ix_auto", val=1)
    s += btn(240, 9, 38, 38, "−", "HB_IX_AUTO_TT", a, ok=o) + btn(366, 9, 38, 38, "+", "HB_IX_AUTO_TT", b, ok=o)
    z = cmp("lt", "hb_ix_s_au", 1)
    s += txt(280, 0, 84, 56, "HB_IX_AUTO_0", "hcenter", size=15, visible=f'"[{z}]"') + txt(280, 0, 84, 56, "@money!" + var("hb_ix_s_au", "D"), "hcenter", size=15, visible=f'"[Not({z})]"')
    return box(x, y, 420, 56, s)


def book() -> str:
    """官股账本。"""
    s = nine(0, 0, 806, 700, "pit", 4)
    for j, (k, v) in enumerate((("HOLD", "hb_ix_val"), ("L_COST", "hb_ix_costs"), ("L_DIV", "hb_ix_div"))):
        s += txt(16 + 190 * j, 12, 170, 20, f"HB_IX_{k}", size=13, alpha=0.7) + txt(16 + 190 * j, 32, 180, 32, "@money!" + var(v, "D"), fmt="#variable", size=24)
    C = ((16, 180, "NAME", "left"), (200, 130, "VAL", "right"), (340, 130, "GAIN", "right"), (480, 90, "SH", "right"), (590, 190, "AUTO", "right"))
    s += "".join(txt(x, 76, w, 24, f"HB_IX_L_{k}", a, size=13, alpha=0.7) for x, w, k, a in C)
    rows = ""
    for n, i in enumerate(ALL, 1):
        k = i[0]
        g = f"Subtract_CFixedPoint(GetPlayer.MakeScope.Var('hb_ix_val_{k}').GetValue, GetPlayer.MakeScope.Var('hb_ix_cost_{k}').GetValue)"
        r = img(0, 0, 774, 1, "rule") + img(0, 3, 28, 28, f"gfx/interface/icons/goods_icons/{i[2]}.dds") + txt(36, 0, 140, 34, f"HB_IX_N_{k}")
        r += txt(184, 0, 130, 34, "@money!" + var(f"hb_ix_val_{k}", "D"), "right", "#variable") + txt(324, 0, 130, 34, f"@money![{g}|D+=]", "right") + txt(464, 0, 90, 34, var(f"hb_ix_y_{k}", "1") + "%", "right")
        r += "".join(txt(574, 0, 190, 34, "@money!" + f"{v:,}", "right", visible=f'"[{cmp("eq", f"hb_ix_ai_{k}", q)}]"') for q, v in enumerate(AUTO) if v)
        r += hit(774, 34, sgui("hb_ui_ix_pick", val=n)[1])
        rows += f'widget = {{ visible = "[Or({cmp("gt", f"hb_ix_u_{k}", 0)}, {cmp("gt", f"hb_ix_ai_{k}", 0)})]" size = {{ 774 34 }}\n' + ind(r) + "}\n"
    s += f"scrollarea = {{ position = {{ 16 102 }} size = {{ 784 586 }} scrollbarpolicy_horizontal = always_off scrollbar_vertical = {{ using = vertical_scrollbar }} scrollwidget = {{\n\tflowcontainer = {{ direction = vertical ignoreinvisible = yes\n{ind(rows, 2)}\t}}\n}} }}\n"
    return s


def firms() -> str:
    """公司股。"""
    s = nine(0, 0, 806, 700, "pit", 4)
    for x, w, k, a in ((66, 240, "NAME", "left"), (320, 120, "PX", "right"), (460, 120, "CHG", "right"), (600, 180, "PPL", "right")):
        s += txt(x, 10, w, 24, f"HB_IX_C_{k}", a, size=13, alpha=0.7)
    c = lambda v, f: f"[Company.MakeScope.Var('{v}').GetValue|{f}]"
    listed = "Company.MakeScope.Var('hb_cpx').IsSet"
    r = img(0, 0, 774, 1, "rule") + img(4, 5, 36, 36, "[Company.GetCompanyType.GetIcon]") + txt(50, 0, 250, 46, "[Company.GetNameNoIcon]")
    r += f'widget = {{ visible = "[{listed}]" size = {{ 774 46 }} alwaystransparent = yes\n' + ind(txt(304, 0, 120, 46, c("hb_cpx", "0"), "right", "#variable", 18) + txt(444, 0, 120, 46, c("hb_cchg", "+=1") + "%", "right") + txt(584, 0, 180, 46, "@money!" + c("hb_cppl", "0"), "right")) + "}\n"
    r += txt(444, 0, 320, 46, "HB_IX_C_OFF", "right", visible=f'"[Not({listed})]"', alpha=0.6) + hit(774, 46, "InformationPanelBar.OpenCompanyPanel(Company.Self)", "HB_CO_TT")
    s += txt(16, 60, 774, 40, "HB_IX_C_NONE", "hcenter", alpha=0.6, visible='"[IsDataModelEmpty(AccessPlayer.GetCompanies)]"')
    s += f"flowcontainer = {{ position = {{ 16 36 }} direction = vertical datamodel = \"[AccessPlayer.GetCompanies]\" item = {{ widget = {{ size = {{ 774 46 }}\n{ind(r, 2)}\t}} }} }}\n"
    return s


def tape() -> str:
    """滚动的行情。"""
    one = "".join(f'widget = {{ visible = "[{cmp("ge", f"hb_ix_age_{i[0]}", 3)}]" size = {{ 150 32 }} alwaystransparent = yes\n'
                  + ind(txt(0, 0, 50, 32, f"HB_IX_N_{i[0]}", size=14) + txt(50, 0, 34, 32, var(f"hb_ix_px_{i[0]}"), size=14) + pct(84, 0, 62, 32, f"hb_ix_pc_{i[0]}", size=14)) + "}\n" for i in ALL)
    row = "flowcontainer = {\n\tignoreinvisible = yes\n" + ind(one) + "}\n"
    return ('widget = {\n\tposition = { 2 78 }\n\tsize = { 1282 32 }\n\tscissor = yes\n\talwaystransparent = yes\n' + ind(img(0, 0, 1282, 32, "pit_flat") + img(0, 31, 1282, 1, "rule")
            + "flowcontainer = {\n\tstate = { name = go next = back trigger_on_create = yes duration = 110 position = { -5400 0 } }\n\tstate = { name = back next = go duration = 0 position = { 0 0 } }\n" + ind(row * 5) + "}\n") + "}\n")


def gui() -> str:
    ok = "And(And(IsInGame, And(Not(IsPauseMenuShown), GetMetaPlayer.GetPlayedOrObservedCountry.IsValid)), And(GetPlayer.MakeScope.Var('hb_ix_v2').IsSet, {}))"
    tab = lambda n: f"GetVariableSystem.HasValue('hb_ix_tab', '{n}')"
    first = f"Not(Or({tab(1)}, {tab(2)}))"
    s = img(2, 2, 1282, 76, "bar", spriteType="Corneredstretched", spriteborder="{ 0 4 }", texture_density=2)
    s += f'icon = {{ position = {{ 2 4 }} size = {{ 1282 72 }} texture = "gfx/interface/backgrounds/fancy_pattern.dds" spriteType = Corneredtiled spriteborder = {{ 0 0 }} texture_density = 2 alpha = 0.1 alwaystransparent = yes }}\n'
    s += txt(22, 8, 130, 62, "HB_IX_NAME", fmt="#header", size=32)
    for x, w, k, v in ((170, 160, "DAY", "[TimeKeeper.GetCurrentDate.Format('y年 m月 d日')]"), (330, 130, "CASH", "@money!" + var("hb_ix_cash", "D")), (470, 100, "RATE", var("hb_felt", "1") + "%"), (580, 150, "HOLD", "@money!" + var("hb_ix_val", "D"))):
        s += txt(x, 14, w, 20, f"HB_IX_{k}", size=13, alpha=0.7) + txt(x, 34, w, 30, v, fmt="#variable", size=19)
    s += tape()
    for n, c in ((0, first), (1, tab(1)), (2, tab(2))):
        s += btn(22 + 98 * n, 122, 90, 40, f"HB_IX_T_{n}", "", f"GetVariableSystem.Set('hb_ix_tab', '{n}')", on=c, size=15)
    s += btn(1174, 122, 90, 40, "", "HB_IX_FLIP_TT", "GetVariableSystem.Toggle('hb_ix_flip')", inner=txt(0, 0, 90, 40, "HB_IX_FLIP_0", "hcenter", size=15, visible=f'"[Not({FLIP})]"', alwaystransparent="yes")
             + txt(0, 0, 90, 40, "HB_IX_FLIP_1", "hcenter", size=15, visible=f'"[{FLIP}]"', alwaystransparent="yes"))
    for c, body in ((first, wall()), (tab(1), firms()), (tab(2), book())):
        s += box(22, 174, 806, 772, body, vis=c)
    s += box(846, 174, 420, 812, right() + auto(0, 756))
    return f"""# 交易所：由 tools/hubu_exch_gen.py 生成，勿手改。从户部“市面”页打开，摆在户部窗口右边
widget = {{
	name = "hb_ix_entry"
	size = {{ 613 200 }}
	parentanchor = left|top
	layer = windows_layer
	alwaystransparent = yes
	visible = "[{ok.format("GetVariableSystem.Exists('hb_open')")}]"
{ind(van.btn(120, 120, 72, 34, "HB_IX_NAME", "HB_IX_TT", "GetVariableSystem.Toggle('hb_ix_open')", on="GetVariableSystem.Exists('hb_ix_open')"))}}}
widget = {{
	name = "hb_ix_window"
	size = {{ 1286 1000 }}
	position = {{ 620 76 }}
	parentanchor = left|top
	layer = windows_layer
	visible = "[{ok.format("And(GetVariableSystem.Exists('hb_open'), GetVariableSystem.Exists('hb_ix_open'))")}]"
{ind(bg("slab", 4) + s)}	close_button_large = {{
		position = {{ -10 12 }}
		parentanchor = right|top
		onclick = "[GetVariableSystem.Clear('hb_ix_open')]"
	}}
}}"""


if __name__ == "__main__":
    main()
