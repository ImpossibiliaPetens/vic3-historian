"""生成“税”：各样税的脚本、文字、财政面板里那一页与图标。改税只改下面这张表，再跑一遍。

用法：python -X utf8 tools/hubu_tax_gen.py
实收不靠估：引擎每七天才重算一次税入，周与周之间杂音约千分之三（实测中英法三国）。新税落在引擎的四种税上（人头、所得、红利、土地），
同一种的税基一样，所以每月挑一种（刚改过的先挑），这一种的新税全停一周，看少收多少，再恢复。
差额除以合计税率，就是税率一收多少（hb_tx_u_*），各样按自己的税率分。太小的（当税）单独量会被杂音盖住。
"""
from pathlib import Path

from hubu_ui_kit import T, bar, bg, box, btn, cmp, img, ind, nine, num, pbar, pm, sgui, slider, stack, txt

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/hubu_difang"
GAME = Path("D:/steam/steamapps/common/Victoria 3/game")
# 键、名、图标、引擎里的税、重税时的税率、看哪种建筑（几级算满）、开征条件、条件说明、谁交
TAX = [
    ("yan", "盐课", "盐课", "tax_per_capita_add", 0.20, None, "always = yes", "随时可开", "按人头，人人都交"),
    ("suode", "所得税", "所得税", "tax_income_add", 0.08, ("financial_district", 20), "", "要有金融区", "拿工钱的人"),
    ("yingye", "营业税", "营业税", "tax_dividends_add", 0.10, ("urban_center", 60), "", "要有城市中心", "厂主、店主"),
    ("chuang", "门窗税", "门窗税", "tax_per_capita_add", 0.06, ("glassworks", 15), "", "要有玻璃厂", "按户，人人都交"),
    ("yinhua", "印花税", "印花税", "tax_dividends_add", 0.04, ("paper_mill", 15), "", "要有造纸厂", "厂主、商人、田主"),
    ("yichan", "遗产税", "遗产税", "tax_dividends_add", 0.06, None,
     "OR = { has_law_or_variant = law_type:law_proportional_taxation has_law_or_variant = law_type:law_graduated_taxation }",
     "要行比例税制或累进税制", "有产业的人家"),
    ("qi", "契税", "契税", "tax_dividends_add", 0.015, None, "always = yes", "随时可开", "买田买房的人家"),
    ("dang", "当税", "当税", "tax_per_capita_add", 0.01, ("urban_center", 60), "", "要有城市中心", "当铺，转嫁给当东西的人"),
    ("cao", "漕粮", "漕粮", "tax_land_add", 0.06, ("port", 20), "", "要有港口，粮食走水路进京", "种田的和田主"),
    ("zy", "烟草专卖", "", "tax_per_capita_add", 0.05, ("tobacco_plantation", 10), "", "要有烟草种植园", "抽烟的人"),
    ("zj", "烧酒专卖", "", "tax_per_capita_add", 0.05, ("food_industry", 10), "", "要有食品厂", "喝酒的人"),
    ("tt", "糖税", "", "tax_per_capita_add", 0.03, ("sugar_plantation", 10), "", "要有甘蔗种植园", "吃糖的人"),
]
SEE = {"suode": "金融区", "yingye": "城市中心", "chuang": "玻璃厂", "yinhua": "造纸厂", "dang": "城市中心", "cao": "港口", "zy": "烟草种植园", "zj": "食品厂", "tt": "甘蔗种植园"}
OLD = ["yan", "cao", "qi", "dang"]  # 大清本来就收，不另要税吏；大清开局就收轻的
GOODS = {"zy": "tobacco", "zj": "liquor", "tt": "sugar"}
BASE = [("tian", "田赋"), ("guan", "海关"), ("xf", "烟酒茶税")]  # 引擎自己收的
HIT = {"zy": ("building_tobacco_plantation_throughput_add", -0.1), "zj": ("building_food_industry_throughput_add", -0.05), "tt": ("building_sugar_plantation_throughput_add", -0.1)}  # 专卖压着生意
SHARE = {"qi": 100, "dang": 100}  # 归省的老规矩；其余从零起
KIND = {"tax_per_capita_add": "poll", "tax_income_add": "inc", "tax_dividends_add": "div", "tax_land_add": "land"}
KS = list(KIND.values())
LV = ["不收", "轻", "中", "重"]


def write(rel: str, text: str) -> None:
    p = MOD / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\ufeff" + text.strip("\n") + "\n", encoding="utf-8", newline="\n")


def gate(t) -> str:
    return t[6] or f"any_scope_state = {{ has_building = building_{t[5][0]} }}"


def effects() -> str:
    init = "".join(f"\tset_variable = {{ name = hb_tx_{v}_{t[0]} value = 0 }}\n" for t in TAX for v in ("l", "p", "m", "e", "b", "n", "x"))
    init += "".join(f"\tset_variable = {{ name = hb_tx_{v}_{k} value = 0 }}\n" for k in KS for v in ("u", "q", "r"))
    init += "".join(f"\tset_variable = {{ name = hb_tx_p_{k} value = {v} }}\n" for k, v in SHARE.items())
    init += "".join(f"\tset_variable = {{ name = hb_tx_{v} value = 0 }}\n" for v in ("p_guan", "p_xf", "insp", "g_poll", "g_inc", "g_div", "g_cons", "g_tar"))
    init += "\tif = {\n\t\tlimit = { exists = c:CHI this = c:CHI }\n" + "".join(f"\t\tset_variable = {{ name = hb_tx_l_{k} value = 1 }}\n" for k in OLD) + "\t}\n"
    zero = "".join(f"\tset_local_variable = {{ name = hb_txb_{t[0]} value = 0 }}\n" for t in TAX if t[5])
    kinds = {}
    for x in TAX:
        if x[5]:
            kinds.setdefault(x[5][0], []).append(x[0])
    loop = "".join(f"\t\t\t{'if' if i == 0 else 'else_if'} = {{\n\t\t\t\tlimit = {{ is_building_type = building_{b} }}\n"
                   + "".join(f"\t\t\t\tchange_local_variable = {{ name = hb_txb_{k} add = {{ value = level multiply = occupancy }} }}\n" for k in ks) + "\t\t\t}\n" for i, (b, ks) in enumerate(kinds.items()))
    base = "".join(
        f"\tset_variable = {{ name = hb_tx_b_{t[0]} value = "
        + (f"{{ value = local_var:hb_txb_{t[0]} divide = {t[5][1]} max = 1 }}" if t[5] else "1") + " }\n" for t in TAX)
    base += "".join(f"\tset_variable = {{ name = hb_tx_n_{t[0]} value = local_var:hb_txb_{t[0]} }}\n" for t in TAX if t[5])
    put = "".join(f"\thb_tx_put = {{ X = {t[0]} }}\n" for t in TAX)
    pay = "".join(f"\thb_tx_count = {{ X = {t[0]} K = {KIND[t[3]]} V = {t[4]} }}\n" for t in TAX)
    pickq = "".join(f"\tif = {{\n\t\tlimit = {{ var:hb_tx_q_{k} = 1 }}\n\t\tset_variable = {{ name = hb_tx_cur value = {i} }}\n\t}}\n" for i, k in enumerate(KS, 1))
    n = len(KS)
    turn = "".join(f"\tif = {{\n\t\tlimit = {{ var:hb_tx_rot = {i * 3} }}\n\t\tset_variable = {{ name = hb_tx_cur value = {i} }}\n\t}}\n" for i in range(1, n + 1))
    rot = lambda e: "".join(f"\t\tif = {{\n\t\t\tlimit = {{ var:hb_tx_cur = {i} }}\n{e(k)}\t\t}}\n" for i, k in enumerate(KS, 1))
    of = lambda k: [t for t in TAX if KIND[t[3]] == k]
    stop = rot(lambda k: "".join(f"\t\t\thb_tx_off = {{ X = {t[0]} }}\n" for t in of(k)))
    resume = rot(lambda k: f"\t\t\thb_tx_read = {{ K = {k} }}\n" + "".join(f"\t\t\thb_tx_put = {{ X = {t[0]} }}\n" for t in of(k)))
    rate = "".join(f"\tset_variable = {{ name = hb_tx_r_{k} value = {{ value = 0 " + " ".join(f"add = {{ value = var:hb_tx_m_{t[0]} multiply = {t[4]} }}" for t in of(k)) + " } }\n" for k in KS)
    acts = "".join(f"hb_act_tx_set_{t[0]} = {{ if = {{ limit = {{ hb_can_tx_set_{t[0]} = yes }} hb_tx_set = {{ X = {t[0]} K = {KIND[t[3]]} }} }} }}\n" for t in TAX)
    acts += "".join(f"hb_act_tx_share_{k} = {{ hb_tx_split = {{ X = {k} }} }}\n" for k in [t[0] for t in TAX] + ["guan", "xf"])
    acts += """hb_act_tx_insp = {
	if = {
		limit = { hb_can_tx_insp = yes }
		change_variable = { name = hb_tx_insp add = scope:v }
		hb_tx_clear = yes
		hb_tx_putall = yes
		hb_tx_money = yes
	}
}
"""
    rows = "".join(f"\thb_tx_row = {{ X = {t[0]} }}\n" for t in TAX)
    return f"""
# 税：由 tools/hubu_tax_gen.py 生成，勿手改。每月入口 hb_tx_month（country scope），在 hb_prov 之前，省里的份子当月入库
# hb_tx_l_* 轻重 0–3  hb_tx_p_* 归省百分之几  hb_tx_b_* 有没有东西可收 0–1  hb_tx_m_* 眼下的税率倍数  hb_tx_u_* 三种税各自税率一收多少（一周）  hb_tx_r_* 眼下合计税率  hb_tx_e_* 一周实收
# hb_tx_g_* 引擎一周收的人头、所得、红利、消费、关税，脚本读不到，由界面递进来（hb_tx_feed）；没有界面的国家是零，只算新税
# hb_tx_x_* 应收  hb_tx_a_* b_ c_ 分段条：国库、加省、加贪墨各累计到几成，余下是没收上来的
# 钱怎么走：百姓 → 国库（引擎的税）→ 各省省库、官吏工资（贪墨七成）、投资池（督抚私产，贪墨三成）
hb_tx_month = {{
	if = {{
		limit = {{ NOT = {{ has_variable = hb_tx_ready }} }}
		hb_tx_init = yes
	}}
	set_variable = {{ name = hb_tx_want value = 1 }}
	hb_tx_strata = yes
	hb_tx_clear = yes
	hb_tx_base = yes
	hb_tx_putall = yes
	# 量哪一样：刚改过的先量，不然挨个轮
	change_variable = {{ name = hb_tx_rot add = 1 }}
	if = {{
		limit = {{ var:hb_tx_rot > {n * 3} }}
		set_variable = {{ name = hb_tx_rot value = 1 }}
	}}
	# 停收要少收一周的钱，所以改过的当月量，没改的一年各量一回
	set_variable = {{ name = hb_tx_cur value = 0 }}
{turn}{pickq}	set_variable = {{ name = hb_tx_lj value = {{ value = 0 every_scope_state = {{ limit = {{ has_variable = hb_pm_lijin_rev }} add = var:hb_pm_lijin_rev }} divide = 4.35 }} }}
	if = {{
		limit = {{ var:hb_tx_cur > 0 }}
		set_variable = {{ name = hb_tx_spin value = 1 days = 20 }}
		trigger_event = {{ id = hb_tax.1 days = 8 }}
	}}
	hb_tx_money = yes
	hb_tx_pay = yes
}}
hb_tx_init = {{
	set_variable = hb_tx_ready
{init}	set_variable = {{ name = hb_tx_all value = 0 }}
	set_variable = {{ name = hb_tx_gov value = 0 }}
	set_variable = {{ name = hb_tx_prov value = 0 }}
	set_variable = {{ name = hb_tx_graft value = 0 }}
	set_variable = {{ name = hb_tx_rot value = 0 }}
	set_variable = {{ name = hb_tx_cur value = 0 }}
	set_variable = {{ name = hb_tx_t0 value = 0 }}
}}
# 查得清几成：官员够不够 30，税收能力 30，识字 25，银行账目 15，查税官每员 6
hb_tx_clear = {{
	set_variable = {{ name = hb_tx_c1 value = {{ value = 30 if = {{ limit = {{ bureaucracy < 0 }} add = {{ value = bureaucracy divide = 20 }} }} min = 0 }} }}
	set_variable = {{ name = hb_tx_c2 value = {{ value = tax_waste multiply = -60 divide = {{ value = tax_income min = 1 }} add = 30 min = 0 }} }}
	set_variable = {{ name = hb_tx_c3 value = {{ value = literacy_rate multiply = 25 }} }}
	set_variable = {{ name = hb_tx_c4 value = {{ value = 0 if = {{ limit = {{ hb_has_bank = yes }} add = 15 }} }} }}
	set_variable = {{ name = hb_tx_c value = {{ value = var:hb_tx_c1 add = var:hb_tx_c2 add = var:hb_tx_c3 add = var:hb_tx_c4 add = {{ value = var:hb_tx_insp multiply = 6 }} min = 10 max = 100 }} }}
	set_local_variable = {{ name = hb_v value = var:hb_tx_insp }}
	hb_tx_mod = {{ M = hb_tx_mod_insp }}
}}
hb_tx_base = {{
{zero}	every_scope_state = {{
		every_scope_building = {{
{loop}		}}
	}}
{base}}}
hb_tx_putall = {{
{put}	set_local_variable = {{ name = hb_v value = {{ value = 0 {' '.join(f'if = {{ limit = {{ var:hb_tx_l_{t[0]} > 0 }} add = 1 }}' for t in TAX if t[0] not in OLD)} }} }}
	hb_tx_mod = {{ M = hb_tx_mod_men }}
{rate}}}
hb_tx_put = {{
	set_local_variable = {{ name = hb_v value = {{ value = var:hb_tx_l_$X$ divide = 3 multiply = var:hb_tx_b_$X$ multiply = var:hb_tx_c divide = 100 }} }}
	set_variable = {{ name = hb_tx_m_$X$ value = local_var:hb_v }}
	hb_tx_mod = {{ M = hb_tx_mod_$X$ }}
}}
hb_tx_mod = {{
	if = {{
		limit = {{ has_modifier = $M$ }}
		remove_modifier = $M$
	}}
	if = {{
		limit = {{ local_var:hb_v > 0 }}
		add_modifier = {{ name = $M$ multiplier = local_var:hb_v }}
	}}
}}
# 改一样税：当时就换税率，排到下月头一个量
hb_tx_set = {{
	set_variable = {{ name = hb_tx_l_$X$ value = scope:v }}
	if = {{	# 正量着别的，作罢，免得混在一起
		limit = {{ has_variable = hb_tx_spin }}
		remove_variable = hb_tx_spin
	}}
	set_variable = {{ name = hb_tx_q_$K$ value = 1 }}
	hb_tx_putall = yes
	hb_tx_money = yes
}}
hb_tx_split = {{
	set_variable = {{ name = hb_tx_p_$X$ value = {{ value = 100 subtract = scope:v min = 0 max = 100 }} }}
	hb_tx_money = yes
}}
# 每月轮一种：停收一周，看少收多少，再照旧
hb_tx_stop = {{
	if = {{
		limit = {{ has_variable = hb_tx_spin }}
		set_variable = {{ name = hb_tx_t0 value = tax_income }}
{stop}		trigger_event = {{ id = hb_tax.2 days = 7 }}
	}}
}}
hb_tx_resume = {{
	if = {{
		limit = {{ has_variable = hb_tx_spin }}
{resume}		remove_variable = hb_tx_spin
	}}
}}
hb_tx_off = {{
	if = {{
		limit = {{ has_modifier = hb_tx_mod_$X$ }}
		remove_modifier = hb_tx_mod_$X$
	}}
}}
hb_tx_read = {{	# 头一回照抄，往后新旧各半，免得跟着杂音跳
	if = {{
		limit = {{ var:hb_tx_r_$K$ > 0.001 }}
		set_local_variable = {{ name = hb_v value = {{ value = var:hb_tx_t0 subtract = tax_income divide = var:hb_tx_r_$K$ min = 0 }} }}
		if = {{
			limit = {{ var:hb_tx_u_$K$ > 0 }}
			set_local_variable = {{ name = hb_v value = {{ value = local_var:hb_v add = var:hb_tx_u_$K$ divide = 2 }} }}
		}}
		set_variable = {{ name = hb_tx_u_$K$ value = local_var:hb_v }}
	}}
	set_variable = {{ name = hb_tx_q_$K$ value = 0 }}
}}
hb_tx_count = {{
	set_variable = {{ name = hb_tx_e_$X$ value = {{ value = var:hb_tx_u_$K$ multiply = var:hb_tx_m_$X$ multiply = $V$ }} }}
	set_variable = {{ name = hb_tx_o_$X$ value = {{ value = var:hb_tx_u_$K$ multiply = var:hb_tx_b_$X$ multiply = var:hb_tx_c divide = 300 multiply = $V$ }} }}	# 没开的按轻的估
	change_variable = {{ name = hb_tx_all add = var:hb_tx_e_$X$ }}
}}
# 一样税的账：local hb_z 收上来的 hb_n 没收上来的 hb_g 贪墨百分之几 hb_s 归省百分之几
hb_tx_row = {{
	set_local_variable = {{ name = hb_z value = var:hb_tx_e_$X$ }}
	set_local_variable = {{ name = hb_n value = {{ value = 100 subtract = var:hb_tx_c divide = var:hb_tx_c multiply = var:hb_tx_e_$X$ }} }}
	set_local_variable = {{ name = hb_g value = var:hb_tx_gr }}
	set_local_variable = {{ name = hb_s value = var:hb_tx_p_$X$ }}
	hb_tx_book = {{ X = $X$ }}
}}
hb_tx_book = {{
	set_variable = {{ name = hb_tx_z_$X$ value = local_var:hb_z }}
	set_variable = {{ name = hb_tx_w_$X$ value = local_var:hb_n }}
	set_variable = {{ name = hb_tx_x_$X$ value = {{ value = local_var:hb_z add = local_var:hb_n }} }}
	set_variable = {{ name = hb_tx_t_$X$ value = {{ value = local_var:hb_z multiply = local_var:hb_g divide = 100 }} }}
	set_variable = {{ name = hb_tx_s_$X$ value = {{ value = local_var:hb_z subtract = var:hb_tx_t_$X$ }} }}
	set_variable = {{ name = hb_tx_v_$X$ value = {{ value = var:hb_tx_s_$X$ multiply = local_var:hb_s divide = 100 }} }}
	set_variable = {{ name = hb_tx_k_$X$ value = {{ value = var:hb_tx_s_$X$ subtract = var:hb_tx_v_$X$ }} }}
	set_local_variable = {{ name = hb_d value = {{ value = var:hb_tx_x_$X$ min = 0.01 }} }}
	set_variable = {{ name = hb_tx_a_$X$ value = {{ value = var:hb_tx_k_$X$ divide = local_var:hb_d }} }}
	set_variable = {{ name = hb_tx_i_$X$ value = {{ value = var:hb_tx_s_$X$ divide = local_var:hb_d }} }}
	set_variable = {{ name = hb_tx_c_$X$ value = {{ value = local_var:hb_z divide = local_var:hb_d }} }}
	set_variable = {{ name = hb_tx_y_$X$ value = {{ value = 100 subtract = local_var:hb_s divide = 100 }} }}
	change_variable = {{ name = hb_tx_gov add = var:hb_tx_k_$X$ }}
	change_variable = {{ name = hb_tx_prov add = var:hb_tx_v_$X$ }}
	change_variable = {{ name = hb_tx_graft add = var:hb_tx_t_$X$ }}
	change_variable = {{ name = hb_tx_lost add = local_var:hb_n }}
}}
hb_tx_money = {{
	set_variable = {{ name = hb_tx_all value = 0 }}
	set_local_variable = {{ name = hb_v value = 0 }}
{pay}	# 贪墨：账越查不清贪得越多，新税一成到三成；田赋、烟酒茶税有旧册子管着，打四折；海关有洋账房，打两折
	set_variable = {{ name = hb_tx_gr value = {{ value = 100 subtract = var:hb_tx_c multiply = 0.22 add = 8 }} }}
	set_variable = {{ name = hb_tx_gov value = 0 }}
	set_variable = {{ name = hb_tx_prov value = 0 }}
	set_variable = {{ name = hb_tx_graft value = 0 }}
	set_variable = {{ name = hb_tx_lost value = 0 }}
{rows}	# 省里、官吏、走私的分别要拨多少：只拨新税和关税消费税的，田赋留成由 hb_prov 拨过了
	set_local_variable = {{ name = hb_z value = {{ value = var:hb_tx_g_tar min = 0 }} }}
	set_local_variable = {{ name = hb_n value = {{ value = 100 subtract = var:hb_tx_c multiply = 0.001 multiply = local_var:hb_z }} }}
	set_local_variable = {{ name = hb_free value = local_var:hb_n }}
	set_local_variable = {{ name = hb_z value = {{ value = local_var:hb_z subtract = local_var:hb_n }} }}
	set_local_variable = {{ name = hb_g value = {{ value = var:hb_tx_gr multiply = 0.2 }} }}
	set_local_variable = {{ name = hb_s value = var:hb_tx_p_guan }}
	hb_tx_book = {{ X = guan }}
	set_local_variable = {{ name = hb_z value = {{ value = var:hb_tx_g_cons min = 0 }} }}
	set_local_variable = {{ name = hb_n value = {{ value = 100 subtract = var:hb_tx_c multiply = 0.0025 multiply = local_var:hb_z }} }}
	change_local_variable = {{ name = hb_free add = local_var:hb_n }}
	set_local_variable = {{ name = hb_z value = {{ value = local_var:hb_z subtract = local_var:hb_n }} }}
	set_local_variable = {{ name = hb_g value = {{ value = var:hb_tx_gr multiply = 0.4 }} }}
	set_local_variable = {{ name = hb_s value = var:hb_tx_p_xf }}
	hb_tx_book = {{ X = xf }}
	set_local_variable = {{ name = hb_give value = var:hb_tx_prov }}
	set_local_variable = {{ name = hb_z value = {{ value = var:hb_tx_g_poll add = var:hb_tx_g_inc add = var:hb_tx_g_div subtract = var:hb_tx_all min = 0 }} }}
	set_local_variable = {{ name = hb_n value = 0 }}
	if = {{
		limit = {{ local_var:hb_z > 0 }}
		set_local_variable = {{ name = hb_n value = {{ value = tax_waste min = 0 }} }}
	}}
	set_local_variable = {{ name = hb_g value = {{ value = var:hb_tx_gr multiply = 0.4 }} }}
	set_local_variable = {{ name = hb_s value = 25 }}
	if = {{
		limit = {{ has_variable = hb_keep }}
		set_local_variable = {{ name = hb_s value = var:hb_keep }}
	}}
	hb_tx_book = {{ X = tian }}
	set_local_variable = {{ name = hb_z value = var:hb_tx_lj }}
	set_local_variable = {{ name = hb_n value = 0 }}
	set_local_variable = {{ name = hb_g value = 0 }}
	set_local_variable = {{ name = hb_s value = 100 }}
	hb_tx_book = {{ X = lijin }}
	hb_tx_who = yes
	# 总条：国库、省、贪墨、没收上来
	set_local_variable = {{ name = hb_d value = {{ value = var:hb_tx_gov add = var:hb_tx_prov add = var:hb_tx_graft add = var:hb_tx_lost min = 1 }} }}
	set_variable = {{ name = hb_tx_a_all value = {{ value = var:hb_tx_gov divide = local_var:hb_d }} }}
	set_variable = {{ name = hb_tx_i_all value = {{ value = var:hb_tx_gov add = var:hb_tx_prov divide = local_var:hb_d }} }}
	set_variable = {{ name = hb_tx_c_all value = {{ value = 1 subtract = {{ value = var:hb_tx_lost divide = local_var:hb_d }} }} }}
{''.join(f"	set_variable = {{ name = hb_tx_pc_{k} value = {{ value = var:hb_tx_{k} multiply = 100 divide = local_var:hb_d }} }}{chr(10)}" for k in ("gov", "prov", "graft", "lost"))}	# 官吏拿七成，走官署工资：工资总数约合固定开支的一成七（实测）
	set_local_variable = {{ name = hb_v value = {{ value = var:hb_tx_graft multiply = 0.7 divide = {{ value = fixed_expenses multiply = 0.17 min = 100 }} multiply = 100 max = 50 }} }}
	hb_tx_mod = {{ M = hb_tx_mod_graft }}
}}
# 一个月拨一回银子：督抚三成贪墨和走私的进投资池，省里的份子进省库
hb_tx_pay = {{
	if = {{
		limit = {{ var:hb_tx_gov > 0 }}
		set_local_variable = {{ name = hb_txg value = {{ value = var:hb_tx_graft multiply = 0.3 add = {{ value = var:hb_tx_w_guan add = var:hb_tx_w_xf }} multiply = 4.35 }} }}
		set_local_variable = {{ name = hb_txs value = {{ value = var:hb_tx_prov subtract = var:hb_tx_v_tian subtract = var:hb_tx_v_lijin min = 0 multiply = 4.35 }} }}
		add_investment_pool = local_var:hb_txg
		add_treasury = {{ value = local_var:hb_txg add = local_var:hb_txs multiply = -1 }}
		if = {{
			limit = {{ local_var:hb_txs > 0 has_variable = hb_p_taxsum var:hb_p_taxsum > 0 }}
			every_scope_state = {{
				limit = {{ is_incorporated = yes has_variable = hb_p_tax }}
				set_local_variable = {{ name = hb_txv value = {{ value = local_var:hb_txs multiply = var:hb_p_tax divide = owner.var:hb_p_taxsum }} }}
				hb_pm_purse = {{ V = local_var:hb_txv }}
			}}
		}}
	}}
}}
# 三等人各有多少，一年数一回，只给玩家数
hb_tx_strata = {{
	if = {{
		limit = {{
			OR = {{ is_ai = no has_global_variable = hb_debug }}
			OR = {{ var:hb_tx_rot = 0 var:hb_tx_rot = 6 NOT = {{ has_variable = hb_tx_h1 }} }}
		}}
{''.join(f"		set_variable = {{ name = hb_tx_h{i} value = {{ value = 0 every_scope_pop = {{ limit = {{ strata = {s} }} add = total_size }} divide = 1000 }} }}{chr(10)}" for i, s in enumerate(("lower", "middle", "upper"), 1))}	}}
}}
# 谁出钱：人头税按人数摊；所得税算在下、中两等，按人数乘生活水平摊；红利和土地税算在上等；关税、烟酒茶税三等按人数乘生活水平摊
hb_tx_who = {{
	if = {{
		limit = {{ has_variable = hb_tx_h1 has_variable = hb_tx_sol1 }}
		set_local_variable = {{ name = hb_n value = {{ value = var:hb_tx_h1 add = var:hb_tx_h2 add = var:hb_tx_h3 min = 1 }} }}
		set_local_variable = {{ name = hb_q1 value = {{ value = var:hb_tx_h1 multiply = var:hb_tx_sol1 }} }}
		set_local_variable = {{ name = hb_q2 value = {{ value = var:hb_tx_h2 multiply = var:hb_tx_sol2 }} }}
		set_local_variable = {{ name = hb_q3 value = {{ value = var:hb_tx_h3 multiply = var:hb_tx_sol3 }} }}
		set_local_variable = {{ name = hb_q value = {{ value = local_var:hb_q1 add = local_var:hb_q2 min = 1 }} }}
		set_local_variable = {{ name = hb_qq value = {{ value = local_var:hb_q add = local_var:hb_q3 }} }}
		set_local_variable = {{ name = hb_x value = {{ value = var:hb_tx_g_cons add = var:hb_tx_g_tar }} }}
		set_variable = {{ name = hb_tx_who1 value = {{ value = var:hb_tx_g_poll multiply = var:hb_tx_h1 divide = local_var:hb_n add = {{ value = var:hb_tx_g_inc multiply = local_var:hb_q1 divide = local_var:hb_q }} add = {{ value = local_var:hb_x multiply = local_var:hb_q1 divide = local_var:hb_qq }} }} }}
		set_variable = {{ name = hb_tx_who2 value = {{ value = var:hb_tx_g_poll multiply = var:hb_tx_h2 divide = local_var:hb_n add = {{ value = var:hb_tx_g_inc multiply = local_var:hb_q2 divide = local_var:hb_q }} add = {{ value = local_var:hb_x multiply = local_var:hb_q2 divide = local_var:hb_qq }} }} }}
		set_variable = {{ name = hb_tx_who3 value = {{ value = var:hb_tx_g_poll multiply = var:hb_tx_h3 divide = local_var:hb_n add = var:hb_tx_g_div add = {{ value = local_var:hb_x multiply = local_var:hb_q3 divide = local_var:hb_qq }} }} }}
		set_local_variable = {{ name = hb_q value = {{ value = var:hb_tx_who1 add = var:hb_tx_who2 add = var:hb_tx_who3 min = 1 }} }}
		set_variable = {{ name = hb_tx_whos1 value = {{ value = var:hb_tx_who1 divide = local_var:hb_q }} }}
		set_variable = {{ name = hb_tx_whos2 value = {{ value = var:hb_tx_who2 divide = local_var:hb_q }} }}
		set_variable = {{ name = hb_tx_whos3 value = {{ value = var:hb_tx_who3 divide = local_var:hb_q }} }}
	}}
}}
# 界面把引擎的五样税收和三等人的生活水平递进来，每月一回
hb_tx_feed = {{
	remove_variable = hb_tx_want
{''.join(f"	set_variable = {{ name = hb_tx_g_{k} value = scope:{k} }}{chr(10)}" for k in ("poll", "inc", "div", "cons", "tar"))}{''.join(f"	set_variable = {{ name = hb_tx_sol{i} value = scope:sol{i} }}{chr(10)}" for i in (1, 2, 3))}	hb_tx_money = yes
}}
{acts}"""


def main() -> None:
    from PIL import Image
    write("common/scripted_effects/hb_tax.txt", effects())
    write("events/hb_tax.txt", "namespace = hb_tax\n# 量实收：1 停收一样；2 七天后恢复\n" + "\n".join(f"hb_tax.{i} = {{\n\ttype = country_event\n\thidden = yes\n\timmediate = {{ {e} }}\n}}" for i, e in ((1, "hb_tx_stop = yes"), (2, "hb_tx_resume = yes"))))
    write("common/scripted_triggers/hb_tax.txt", "# 由 tools/hubu_tax_gen.py 生成。scope:v 是界面递进来的数\n" + "".join(
        f"hb_tx_gate_{t[0]} = {{ {gate(t)} }}\n"
        f"hb_can_tx_set_{t[0]} = {{ has_variable = hb_tx_ready scope:v >= 0 scope:v <= 3 NOT = {{ var:hb_tx_l_{t[0]} = scope:v }} OR = {{ scope:v < var:hb_tx_l_{t[0]} hb_tx_gate_{t[0]} = yes }} }}\n" for t in TAX)
        + "hb_can_tx_insp = { has_variable = hb_tx_ready OR = { AND = { scope:v > 0 var:hb_tx_insp < 5 } AND = { scope:v < 0 var:hb_tx_insp > 0 } } }\n")
    I = "\ticon = gfx/interface/icons/timed_modifier_icons/modifier_coins_positive.dds\n"
    write("common/static_modifiers/hb_tax.txt", "# 由 tools/hubu_tax_gen.py 生成\n" + "".join(
        f"hb_tx_mod_{t[0]} = {{\n{I}\t{t[3]} = {t[4]}\n" + (f"\t{HIT[t[0]][0]} = {HIT[t[0]][1]}\n" if t[0] in HIT else "") + "}\n" for t in TAX)
        + f"hb_tx_mod_men = {{\n{I}\tcountry_bureaucracy_add = -15\n}}\nhb_tx_mod_graft = {{\n{I}\tcountry_government_wages_mult = 0.01\n}}\n"
        + f"hb_tx_mod_insp = {{\n{I}\tcountry_bureaucracy_add = -20\n\tcountry_government_wages_mult = 0.02\n}}")
    g1 = lambda n, v, e: f"hb_ui_tx_{n} = {{\n\tscope = country\n\tis_shown = {{ is_player = yes }}\n\tis_valid = {{ {v} }}\n\teffect = {{ {e} = yes }}\n}}\n"
    write("common/scripted_guis/hb_tax.txt", "# 由 tools/hubu_tax_gen.py 生成\n" + "".join(g1(f"set_{t[0]}", f"hb_can_tx_set_{t[0]} = yes", f"hb_act_tx_set_{t[0]}") for t in TAX)
          + "".join(g1(f"share_{k}", "has_variable = hb_tx_ready", f"hb_act_tx_share_{k}") for k in [t[0] for t in TAX] + ["guan", "xf"])
          + g1("insp", "hb_can_tx_insp = yes", "hb_act_tx_insp") + g1("feed", "has_variable = hb_tx_want", "hb_tx_feed")
          + "hb_ui_tx_keep = {\n\tscope = country\n\tis_shown = { is_player = yes }\n\tis_valid = {\n\t\tOR = {\n\t\t\tAND = { scope:v < { value = 100 subtract = var:hb_keep } hb_can_keep_up = yes }\n\t\t\tAND = { scope:v > { value = 100 subtract = var:hb_keep } hb_can_keep_down = yes }\n\t\t}\n\t}\n"
            "\teffect = {\n\t\tif = {\n\t\t\tlimit = { scope:v < { value = 100 subtract = var:hb_keep } }\n\t\t\thb_act_keep_up = yes\n\t\t}\n\t\telse = { hb_act_keep_down = yes }\n\t\thb_tx_money = yes\n\t}\n}\n")
    (MOD / "common/customizable_localization/hb_tax.txt").unlink(missing_ok=True)
    var = lambda v, f="0": f"[GetPlayer.MakeScope.Var('{v}').GetValue|{f}]"
    m = lambda v, f="D": "@money!" + var(v, f)
    who3 = "\\n人头税按人数摊；所得税算在下、中两等；红利、土地税算在上等；关税和烟酒茶税按人数乘生活水平摊"
    loc = {"HB_TX_NAME": "税", "HB_TX_ENTRY_TT": "收了哪些税，钱落在谁手里", "HB_TX_GOV": "国库，每周", "HB_TX_PROV": "各省，每周",
           "HB_TX_WAIT": "下月初出账", "HB_TX_BAR_TT": f"国库 {m('hb_tx_gov')}\\n各省 {m('hb_tx_prov')}\\n贪墨 {m('hb_tx_graft')}：官吏拿七成，督抚拿三成\\n没收上来 {m('hb_tx_lost')}：查不清的，落在交税的人和走私的手里",
           "HB_TX_LV": "税赋", "HB_TX_LV_1": "极低", "HB_TX_LV_2": "低", "HB_TX_LV_3": "中等", "HB_TX_LV_4": "高", "HB_TX_LV_5": "极高",
           "HB_TX_CLEAR": "查得清", "HB_TX_INSP": "加派查税官", "HB_TX_INSP_TT": f"已派 {var('hb_tx_insp')} / 5\\n每员：查得清 +6%，官僚力 -20，官署工资 +2%\\n吃亏：漏税的人、贪墨的官吏", "HB_TX_INSP_DN_TT": "撤回一员",
           "HB_TX_CLEAR_TT": f"官员 +{var('hb_tx_c1')}\\n税收能力 +{var('hb_tx_c2')}\\n识字 +{var('hb_tx_c3')}\\n银行账目 +{var('hb_tx_c4')}\\n查税官 +[Multiply_CFixedPoint(GetPlayer.MakeScope.Var('hb_tx_insp').GetValue, '(CFixedPoint)6')|0]",
           "HB_TX_H_ON": "在收的税", "HB_TX_H_OFF": "没开的税", "HB_TX_H_WHO": "谁出钱", "HB_TX_H_WHO_2": "一周　生活水平", "HB_TX_GO": "开征", "HB_TX_ALLON": "都开了",
           "HB_TX_LJ_ON": "准抽", "HB_TX_LJ_OFF": "裁", "HB_TX_LIU": "地方留成，隔半年挪一次，一次五分",
           "HB_TX_S1": "下等人家", "HB_TX_S2": "中等人家", "HB_TX_S3": "上等人家",
           "hb_tx_mod_men": "户部·税吏", "hb_tx_mod_graft": "户部·贪墨", "hb_tx_mod_insp": "户部·查税官"}
    for i in (1, 2, 3):
        loc[f"HB_TX_S{i}_TT"] = f"一周交 {m(f'hb_tx_who{i}')}\\n人口 {var(f'hb_tx_h{i}')}K" + who3
    for i, n in enumerate(LV):
        loc[f"HB_TX_L{i}"] = n
    book = lambda k: f"应收 {m('hb_tx_x_' + k)}\\n没收上来 {m('hb_tx_w_' + k)}\\n贪墨 {m('hb_tx_t_' + k)}\\n国库 {m('hb_tx_k_' + k)}\\n各省 {m('hb_tx_v_' + k)}"
    for k, n, w in (("tian", "田赋", "人头、土地、所得、红利四样，原版法律定的，新税不算在内"), ("guan", "海关", "进出口的货主。查不清的是走私"), ("xf", "烟酒茶税", "买的人。在概览页挑哪些货要税"), ("lijin", "厘金", "过路的货主。全归省库")):
        loc[f"HB_TX_N_{k}"] = n
        loc[f"HB_TX_T_{k}"] = f"谁交：{w}\\n{book(k)}"
    for t in TAX:
        k = t[0]
        loc[f"HB_TX_N_{k}"] = t[1]
        loc[f"hb_tx_mod_{k}"] = "户部·" + t[1]
        men = "" if k in OLD else "\\n官僚力 -15"
        men += f"\\n{SEE[k]}吞吐量 {round(HIT[k][1] * 100)}%" if k in HIT else ""
        loc[f"HB_TX_T_{k}"] = f"谁交：{t[8]}\\n{book(k)}{men}"
        loc[f"HB_TX_G_{k}"] = f"谁交：{t[8]}\\n{t[7]}{men}"
        loc[f"HB_TX_W_{k}_1"] = f"有{SEE[k]} {var('hb_tx_n_' + k)}" if t[5] else ("有比例税制" if k == "yichan" else "随时可开")
        loc[f"HB_TX_W_{k}_0"] = f"没有{SEE[k]}" if t[5] else "没有比例税制"
    loc["HB_TX_SHARE_TT"] = "拨给各省几成，按各省钱粮多少摊。吃亏：国库，少收这几成"
    write("localization/simp_chinese/hb_tax_l_simp_chinese.yml", "l_simp_chinese:\n" + "".join(f' {k}: "{v}"\n' for k, v in loc.items()))
    out = MOD / "gfx/interface/icons/hb_tax"
    out.mkdir(parents=True, exist_ok=True)
    for n, k in [(t[2], t[0]) for t in TAX if t[2]] + [("田赋", "tian"), ("厘金", "lijin"), ("海关", "guan"), ("烟酒茶税", "xf")]:
        Image.open(ROOT / f"design/图标/税/{n}.png").convert("RGBA").save(out / f"{k}.dds")
    (out / "tianfu.dds").unlink(missing_ok=True)
    write("gui/hubu_tax.gui", gui())
    write("gui/scripted_widgets/hubu_tax.txt", "gui/hubu_tax.gui = hb_tax_feed")
    (MOD / "gui/budget_panel.gui").write_text("\ufeff" + patch(), encoding="utf-8", newline="\n")


def patch() -> str:
    """财政面板添一个“税”页签，排在概览后头。原版的文件，不进仓库；游戏更新后重跑一遍。"""
    t = (GAME / "gui/budget_panel.gui").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    a, b = "\t\t\t\tblockoverride \"second_button\"\n", "\t\tblockoverride \"scrollarea_content\"\n\t\t{\n"
    if t.count(a) != 1 or t.count(b) != 1:
        raise SystemExit("原版财政面板变了样，认不出页签")
    i = t.index(a)
    j = t.index(b)
    tabs = t[i:j].replace('"third_button', '"fourth_button').replace('"second_button', '"third_button')
    on = "InformationPanel.IsTabSelected('hubu')"
    mine = "".join(f"\t\t\t\tblockoverride \"second_button{k}\" {{ {v} }}\n" for k, v in (
        ("", 'text = "HB_TX_NAME"'), ("_tooltip", 'tooltip = "HB_TX_ENTRY_TT"'), ("_click", "onclick = \"[InformationPanel.SelectTab('hubu')]\""),
        ("_visibility", f'visible = "[{on}]"'), ("_visibility_checked", f'visible = "[Not({on})]"'), ("_selected", 'text = "HB_TX_NAME"')))
    return t[:i] + mine + tabs + b + "\t\t\thb_tax_page = {}\n\t\t\thb_tax_wait = {}\n\n" + t[j + len(b):]


Pv = "GetPlayer.MakeScope"
V = lambda v, f="0": f"[{Pv}.Var('{v}').GetValue|{f}]"
M = lambda v: "@money!" + V(v, "D")


def pips(k) -> str:
    """名字旁边三格：轻、中、重。点亮着的最上一格就停收。"""
    s = ""
    for i in (3, 2, 1):
        y = 8 + (3 - i) * 15
        on = cmp("ge", f"hb_tx_l_{k}", i)
        top = cmp("eq", f"hb_tx_l_{k}", i)
        a, b = sgui(f"hb_ui_tx_set_{k}", val=i)[1], sgui(f"hb_ui_tx_set_{k}", val=0)[1]
        s += nine(130, y, 11, 12, "well", 4) + img(131, y + 1, 9, 10, "gold_flat", visible=f'"[{on}]"', alpha=0.9)
        s += f'button = {{ position = {{ 126 {y - 1} }} size = {{ 19 15 }} visible = "[Not({top})]" texture = "{T}clear.dds" using = tooltip_ne tooltip = "HB_TX_L{i}" onclick = "[{a}]" }}\n'
        s += f'button = {{ position = {{ 126 {y - 1} }} size = {{ 19 15 }} visible = "[{top}]" texture = "{T}clear.dds" using = tooltip_ne tooltip = "HB_TX_L0" onclick = "[{b}]" }}\n'
    return s


def row(k, icon="", share="", vis="", low="") -> str:
    s = box(0, 0, 145, 61, img(4, 9, 44, 44, icon or f"gfx/interface/icons/hb_tax/{k}.dds") + txt(56, 5, 76, 28, f"HB_TX_N_{k}", fontsize_min=11), f"HB_TX_T_{k}")
    s += box(150, 9, 308, 20, stack(308, 20, [(f"hb_tx_a_{k}", "seg_blue"), (f"hb_tx_i_{k}", "seg_teal"), (f"hb_tx_c_{k}", "seg_red")]), f"HB_TX_T_{k}")
    s += txt(462, 5, 76, 28, M(f"hb_tx_z_{k}"), "right", "#variable")
    if low:
        s += low
    else:
        g = f"[Multiply_CFixedPoint({Pv}.Var('hb_tx_y_{k}').GetValue, '(CFixedPoint)100')|0]"
        p = f"[Subtract_CFixedPoint('(CFixedPoint)100', Multiply_CFixedPoint({Pv}.Var('hb_tx_y_{k}').GetValue, '(CFixedPoint)100'))|0]"
        s += txt(56, 32, 74, 24, f"国库 {g}%", size=14, alpha=0.65, fontsize_min=10) + txt(462, 32, 76, 24, f"省 {p}%", "right", size=14, alpha=0.65)
        s += slider(150, 33, 308, num(f"hb_tx_y_{k}"), lambda v: sgui(share or f"hb_ui_tx_share_{k}", val=v)[1], "HB_TX_LIU" if share else "HB_TX_SHARE_TT")
    s += img(0, 61, 540, 1, "rule")
    return "widget = {\n\tsize = { 540 62 }\n" + (f'\tvisible = "[{vis}]"\n' if vis else "") + ind(s) + "}\n"


def off_row(t) -> str:
    k = t[0]
    ok, act = sgui(f"hb_ui_tx_set_{k}", val=1)
    has = "GreaterThan_CFixedPoint(%s.Var('hb_tx_n_%s').GetValue, '(CFixedPoint)0')" % (Pv, k) if t[5] else ok
    icon = f"gfx/interface/icons/goods_icons/{GOODS[k]}.dds" if k in GOODS else f"gfx/interface/icons/hb_tax/{k}.dds"
    s = img(4, 6, 44, 44, icon) + txt(56, 0, 88, 56, f"HB_TX_N_{k}")
    up = cmp("gt", f"hb_tx_o_{k}", 0)
    s += f'widget = {{ visible = "[{has}]" position = {{ 150 0 }} size = {{ 300 56 }}\n' + ind(
        txt(0, 6, 300, 22, f"HB_TX_W_{k}_1", size=14, fmt="#P") + f'widget = {{ visible = "[{up}]" size = {{ 300 56 }}\n' + ind(txt(0, 28, 300, 22, f"{M('hb_tx_o_' + k)}，收得上 {V('hb_tx_c')}%", size=14, alpha=0.7)) + "}\n"
        + txt(0, 28, 300, 22, f"收得上 {V('hb_tx_c')}%", size=14, alpha=0.7, visible=f'"[Not({up})]"')) + "}\n"
    s += txt(150, 0, 300, 56, f"HB_TX_W_{k}_0", size=14, fmt="#N", visible=f'"[Not({has})]"')
    s += btn(480, 10, 56, 36, "HB_TX_GO", f"HB_TX_G_{k}", act, ok=ok, size=15) + img(0, 55, 540, 1, "rule")
    return (f"widget = {{\n\tvisible = \"[{cmp('eq', f'hb_tx_l_{k}', 0)}]\"\n\tsize = {{ 540 56 }}\n\tusing = tooltip_ne\n\ttooltip = \"HB_TX_G_{k}\"\n" + ind(s) + "}\n")


def head2(l, r="") -> str:
    return f'default_header_2texts = {{ parentanchor = hcenter blockoverride "text1" {{ text = "{l}" }} blockoverride "text2" {{ {f"text = {chr(34)}{r}{chr(34)}" if r else f"raw_text = {chr(34)}{chr(34)}"} }} }}\n'


def gui() -> str:
    c = "GetPlayer"
    s = ""
    for x, k, v in ((0, "HB_TX_GOV", "hb_tx_gov"), (272, "HB_TX_PROV", "hb_tx_prov")):
        s += nine(x, 8, 268, 48, "entry", 4) + txt(x + 12, 8, 130, 48, k, fmt="#variable") + txt(x + 110, 8, 146, 48, f"@money![{Pv}.Var('{v}').GetValue|D+=]", "right", size=21)
    lab = "".join(f'widget = {{ visible = "[{cmp("ge", f"hb_tx_pc_{k}", 7)}]" size = {{ 540 32 }} alwaystransparent = yes\n' + ind(
        bar(0, 0, 540, 32, f'"[FixedPointToFloat({mid})]"', "clear", marker=f'textbox = {{ size = {{ 130 32 }} widgetanchor = center parentanchor = vcenter align = hcenter|vcenter|nobaseline fontsize = 14 raw_text = "{n}{V("hb_tx_pc_" + k)}%" }}')) + "}\n"
        for k, n, mid in (("gov", "国库 ", f"Multiply_CFixedPoint({Pv}.Var('hb_tx_a_all').GetValue, '(CFixedPoint)0.5')"),
                          ("prov", "省 ", f"Multiply_CFixedPoint(Add_CFixedPoint({Pv}.Var('hb_tx_a_all').GetValue, {Pv}.Var('hb_tx_i_all').GetValue), '(CFixedPoint)0.5')"),
                          ("graft", "贪 ", f"Multiply_CFixedPoint(Add_CFixedPoint({Pv}.Var('hb_tx_i_all').GetValue, {Pv}.Var('hb_tx_c_all').GetValue), '(CFixedPoint)0.5')")))
    lab += txt(400, 0, 132, 32, "没收 " + V("hb_tx_pc_lost") + "%", "right", size=14, visible=f'"[{cmp("ge", "hb_tx_pc_lost", 9)}]"', alwaystransparent="yes")
    s += box(0, 66, 540, 32, stack(540, 32, [("hb_tx_a_all", "seg_blue"), ("hb_tx_i_all", "seg_teal"), ("hb_tx_c_all", "seg_red")]) + lab, "HB_TX_BAR_TT")
    s += txt(0, 110, 40, 38, "HB_TX_LV")
    for i, n in enumerate(("VeryLow", "Low", "Medium", "High", "VeryHigh")):
        f = f"{c}.SetTaxLevel{n}"
        s += btn(40 + 101 * i, 110, 96, 38, f"HB_TX_LV_{i + 1}", f"HB_TX_LV_{i + 1}", f"Execute({f})", on=f"Not(IsValid({f}))")
    up, a = sgui("hb_ui_tx_insp", val=1)
    dn, b = sgui("hb_ui_tx_insp", val=-1)
    s += txt(0, 158, 60, 36, "HB_TX_CLEAR")
    s += box(60, 160, 332, 32, pbar(0, 0, 332, 32, f'"[FixedPointToFloat({Pv}.Var(\'hb_tx_c\').GetValue)]"', "seg_teal", 100)
             + txt(12, 0, 100, 32, V("hb_tx_c") + "%", fmt="#variable"), "HB_TX_CLEAR_TT")
    s += pm(399, 161, 30, plus=False, tip="HB_TX_INSP_DN_TT", act=b, ok=dn) + btn(436, 158, 104, 36, "HB_TX_INSP", "HB_TX_INSP_TT", a, ok=up, size=15)
    on = lambda k: cmp("gt", f"hb_tx_l_{k}", 0)
    rows = row("tian", share="hb_ui_tx_keep") + row("guan")
    order = ["yan", "xf", "cao", "lijin", "qi", "dang"] + [t[0] for t in TAX if t[0] not in ("yan", "cao", "qi", "dang")]
    r = "GuiScope.SetRoot(GetPlayer.MakeScope).End"
    lj = "".join(btn(x, 33, 60, 24, f"HB_TX_LJ_{n}", f"HB_UI_PM_LIJIN_{a}_TT", f"GetScriptedGui('hb_ui_pm_lijin_{a.lower()}').Execute({r})", ok=f"GetScriptedGui('hb_ui_pm_lijin_{a.lower()}').IsValid({r})", size=14) for x, n, a in ((150, "ON", "ALLOW"), (216, "OFF", "BAN")))
    lj += txt(462, 32, 76, 24, "省 100%", "right", size=14, alpha=0.65)
    for k in order:
        if k == "xf":
            rows += row(k)
        elif k == "lijin":
            rows += row(k, low=lj)
        else:
            x = row(k, icon=f"gfx/interface/icons/goods_icons/{GOODS[k]}.dds" if k in GOODS else "", vis=on(k))
            rows += x[: x.rindex("}")] + ind(pips(k)) + "}\n"
    offs = "".join(off_row(t) for t in TAX)
    who = ""
    for i, (ic, st) in enumerate((("peasants", "Poor"), ("shopkeepers", "Middle"), ("aristocrats", "Rich")), 1):
        x = img(4, 4, 36, 36, f"gfx/interface/icons/pops_icons/{ic}.dds") + txt(48, 0, 84, 44, f"HB_TX_S{i}") + pbar(140, 8, 220, 28, num(f"hb_tx_whos{i}"), "seg_red" if i == 1 else "seg_teal")
        x += txt(152, 8, 80, 28, f"[Multiply_CFixedPoint({Pv}.Var('hb_tx_whos{i}').GetValue, '(CFixedPoint)100')|0]%", fmt="#variable", size=15) + txt(364, 0, 86, 44, M(f"hb_tx_who{i}"), "right", "#variable") + txt(454, 0, 82, 44, f"[{c}.GetFormattedStandardOfLiving{st}]", "right")
        who += f'widget = {{\n\tsize = {{ 540 44 }}\n\tusing = tooltip_ne\n\ttooltip = "HB_TX_S{i}_TT"\n' + ind(x) + "}\n"
    feed = "GuiScope.SetRoot(GetPlayer.MakeScope)" + "".join(f".AddScope('{n}', MakeScopeValue({e}))" for n, e in (
        ("poll", f"{c}.GetPollTaxIncome"), ("inc", f"{c}.GetIncomeTaxIncome"), ("div", f"{c}.PredictDividendsTaxes"), ("cons", f"{c}.PredictConsumptionTaxes"), ("tar", f"{c}.PredictTariffs"),
        ("sol1", f"{c}.GetAverageStandardOfLivingPoor"), ("sol2", f"{c}.GetAverageStandardOfLivingMiddle"), ("sol3", f"{c}.GetAverageStandardOfLivingRich"))) + ".End"
    return f"""# 税：由 tools/hubu_tax_gen.py 生成，勿手改。hb_tax_page 嵌在财政面板里；hb_tax_feed 看不见，每月把引擎的税收递给脚本
types hubu_tax_types
{{
	type hb_tax_wait = textbox {{	# 开局头一个月还没有账
		visible = "[And(InformationPanel.IsTabSelected('hubu'), Not(GetPlayer.MakeScope.Var('hb_tx_c').IsSet))]"
		parentanchor = hcenter
		size = {{ 540 120 }}
		align = center|nobaseline
		alpha = 0.6
		text = "HB_TX_WAIT"
	}}
	type hb_tax_page = flowcontainer {{
		visible = "[And(InformationPanel.IsTabSelected('hubu'), GetPlayer.MakeScope.Var('hb_tx_c').IsSet)]"
		using = default_content_fade
		using = default_list_position
		direction = vertical
		ignoreinvisible = yes
		margin_bottom = 40
		widget = {{
			parentanchor = hcenter
			size = {{ 540 204 }}
{ind(s, 3)}		}}
{ind(head2("HB_TX_H_ON"), 2)}		flowcontainer = {{
			parentanchor = hcenter
			direction = vertical
			ignoreinvisible = yes
{ind(rows, 3)}		}}
{ind(head2("HB_TX_H_OFF"), 2)}		flowcontainer = {{
			parentanchor = hcenter
			direction = vertical
			ignoreinvisible = yes
{ind(offs, 3)}		}}
{ind(head2("HB_TX_H_WHO", "HB_TX_H_WHO_2"), 2)}		flowcontainer = {{
			parentanchor = hcenter
			direction = vertical
{ind(who, 3)}		}}
	}}
}}
widget = {{
	name = "hb_tax_feed"
	size = {{ 1 1 }}
	alwaystransparent = yes
	visible = "[And(IsInGame, GetMetaPlayer.GetPlayedOrObservedCountry.IsValid)]"
	widget = {{
		size = {{ 1 1 }}
		state = {{ name = feed trigger_when = "[GetPlayer.MakeScope.Var('hb_tx_want').IsSet]" on_start = "[GetScriptedGui('hb_ui_tx_feed').Execute({feed})]" }}
	}}
}}"""


if __name__ == "__main__":
    main()
