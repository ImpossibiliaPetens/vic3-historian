"""国债：路线适配（规格 §18），等内核 neihe 说可以合再运行：python -X utf8 design/待并/国债路线.py [目标 mod 目录，默认 mod/hubu]
逐处替换，对不上就停手，不写半截；重复运行会被拦下。并完即可删。"""
import re, sys
from pathlib import Path
rd = lambda p: p.read_text(encoding="utf-8-sig")
def rep(s, a, b, n=1):
    if s.count(a) != n: sys.exit(f"对不上（{s.count(a)} 处，应 {n}）：{a[:90]!r}")
    return s.replace(a, b)
def block(s, name):
    m = re.search(rf"(?ms)^{re.escape(name)} = \{{.*?^\}}\n", s)
    if not m: sys.exit(f"找不到 {name}")
    return m.group(0)
def inb(s, name, a, b, n=1):
    o = block(s, name); return s.replace(o, rep(o, a, b, n), 1)
def setkey(s, k, val):
    r = re.compile(rf'(?m)^ {k}: ".*"$'); line = f' {k}: "{val}"'
    return r.sub(lambda _: line, s) if r.search(s) else s.rstrip("\n") + "\n" + line + "\n"
def tail(s, k, a, b):
    m = re.search(rf'(?m)^ {k}: ".*"$', s)
    if not m: sys.exit(f"缺文字 {k}")
    return s.replace(m.group(0), rep(m.group(0), a, b), 1)
def save(d):
    for p, s in d.items():
        c = re.sub(r"#.*", "", s)
        if p.suffix == ".txt" and c.count("{") != c.count("}"): sys.exit(f"{p.name} 括号不配")
    for p, s in d.items(): p.write_text(s, encoding="utf-8-sig", newline="\n")
tip = lambda k, b: f"	custom_tooltip = {{\n		text = {k}\n		{b}\n	}}\n"

MOD = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "mod/hubu"
E, T, V, M = (MOD / f"common/{k}/hb_state.txt" for k in ("scripted_effects", "scripted_triggers", "script_values", "static_modifiers"))
Y = MOD / "localization/simp_chinese/hb_state_l_simp_chinese.yml"
e, t, v, m, y = map(rd, (E, T, V, M, Y))
if "hb_st_anar" in e: sys.exit("已经并过了")

# ---- 每月入口 ----
rest = ["rate", "service", "war", "std", "granary", "credit", "mods", "clerk"]
e = rep(e, "	hb_st_lender = yes\n" + "".join(f"	hb_st_{x} = yes\n" for x in rest) + "}\n", '''	hb_st_lender = yes
	hb_st_regime = yes
	if = {	# 无政府：没有国库中枢，欠账一律停付，按钮全灰
		limit = { hb_st_anar = yes }
		hb_st_anar_month = yes
		hb_st_mods = yes
	}
	else = {
''' + "".join(f"		hb_st_{x} = yes\n" for x in rest) + "	}\n}\n")

# ---- 付给百姓、收自百姓 ----
e = rep(e, "# 朝廷付钱给百姓，或从百姓手里收钱，两边同数\n" + block(e, "hb_st_pay_people") + block(e, "hb_st_from_people"), '''# 朝廷付钱给百姓，或从百姓手里收钱，两边同数。
# 指令经济没有投资池：该付的不出库，记进官银行存折 hb_frozen，取不出来也买不到东西；收钱则从存折里划
hb_st_pay_people = {
	if = {
		limit = { hb_st_plan = yes }
		change_variable = { name = hb_frozen add = scope:$AMT$ }
	}
	else = {
		hb_st_pay = { AMT = $AMT$ }
		add_investment_pool = scope:$AMT$
	}
}
hb_st_from_people = {
	if = {
		limit = { hb_st_plan = yes }
		change_variable = { name = hb_frozen subtract = scope:$AMT$ }
	}
	else = {
		hb_st_pool_out = { AMT = $AMT$ }
		add_treasury = scope:$AMT$
	}
}
hb_st_short = {	# 推动短缺；内核没有这一项时不动
	if = {
		limit = { has_variable = hb_shock_short }
		change_variable = { name = hb_shock_short add = $V$ }
	}
}

# ———— 路线（规格 §18）————
hb_st_regime = {
	if = {
		limit = { NOT = { has_variable = hb_frozen } }
		set_variable = { name = hb_frozen value = 0 }	# 官银行存折，镑
	}
	if = {	# 指令经济：欠息转进存折；存折越厚，排队的越多
		limit = { hb_st_plan = yes }
		change_variable = { name = hb_frozen add = var:hb_arrears }
		set_variable = { name = hb_arrears value = 0 }
		clamp_variable = { name = hb_frozen min = 0 max = hb_sv_gdp }
		hb_st_short = { V = hb_sv_frozen_push }
	}
	else_if = {	# 离开指令经济：存折变成朝廷的内债，憋着的钱冲进市面
		limit = { var:hb_frozen > 0 }
		change_variable = {
			name = hb_shock_infl
			add = { value = var:hb_frozen multiply = 10 divide = hb_sv_gdp max = 6 }
		}
		change_variable = { name = hb_bond add = var:hb_frozen }
		set_variable = { name = hb_frozen value = 0 }
	}
	if = {	# 中枢重建：旧账还在，债主又上门了
		limit = {
			has_variable = hb_anar_on
			hb_st_anar = no
		}
		remove_variable = hb_anar_on
	}
}
hb_st_anar_month = {
	if = {
		limit = { NOT = { has_variable = hb_anar_on } }
		set_variable = hb_anar_on
		set_variable = { name = hb_gran_split value = { value = var:hb_gran subtract = var:hb_gran_gap min = 0 } }	# 各省分走的存粮（月），省市模块可读
		set_variable = { name = hb_gran value = 0 }
		set_variable = { name = hb_gran_gap value = 0 }
		if = {
			limit = { has_variable = hb_pledged }
			remove_variable = hb_pledged
		}
		if = {	# 没有朝廷兑付，金票官票都成废纸，民间自用银子
			limit = { NOT = { var:hb_std = 1 } }
			set_variable = { name = hb_std value = 1 }
			change_variable = { name = hb_shock_conf add = -10 }
			change_variable = { name = hb_shock_liq add = -8 }
		}
	}
	hb_st_gran_look = yes
	change_variable = { name = hb_arrears add = hb_sv_bond_interest }
	clamp_variable = { name = hb_arrears min = 0 max = var:hb_bond }
	set_variable = { name = hb_miss value = 0 }
	set_variable = { name = hb_run value = 0 }
	set_variable = { name = hb_demob value = 0 }
	set_variable = { name = hb_war_m value = 0 }
	set_variable = { name = hb_hot_last value = var:hb_hot }
	change_variable = { name = hb_cred multiply = 0.9 }
}
# 赎买旧股（内核在换法当月调一次）：按 hb_mk_void 发内债给原股东，票息只给三厘。
# 至多认产值六成，超出的作废。东家吃亏，信心受挫，朝廷从此背息
hb_st_regime_redeem = {
	if = {
		limit = {
			has_variable = hb_st_ready
			has_variable = hb_mk_void
			var:hb_mk_void > 0
			hb_st_anar = no
		}
		save_scope_value_as = {
			name = hb_x
			value = { value = var:hb_mk_void max = { value = hb_sv_gdp multiply = 0.6 } }
		}
		set_variable = {
			name = hb_bondrate
			value = {
				value = var:hb_bond
				multiply = var:hb_bondrate
				add = { value = scope:hb_x multiply = 3 }
				divide = { value = var:hb_bond add = scope:hb_x min = 1 }
				min = 1
				max = 30
			}
		}
		change_variable = { name = hb_bond add = scope:hb_x }
		change_variable = {
			name = hb_shock_conf
			add = { value = var:hb_mk_void multiply = -20 divide = hb_sv_gdp min = -12 }
		}
	}
}
# 外债一笔勾销（公社选了不认）。得利：不再付息，海关白收回来。
# 代价：债主的洋行倒账，列强一齐断贷封港五年，十年借不到钱，信用见底
hb_st_regime_repudiate = {
	if = {
		limit = { hb_can_repudiate = yes }
		save_scope_as = hb_me
		save_scope_value_as = { name = hb_lost value = { value = var:hb_fdebt multiply = 0.25 } }
		if = {
			limit = {
				has_variable = hb_creditor
				exists = var:hb_creditor
			}
			var:hb_creditor = {
				add_investment_pool = {	# 洋行拿本钱去填窟窿，至多填掉两成
					value = scope:hb_lost
					max = { value = investment_pool multiply = 0.2 }
					min = 0
					multiply = -1
				}
				if = {
					limit = { has_variable = hb_shock_conf }
					change_variable = { name = hb_shock_conf add = -4 }
				}
			}
			change_relations = { country = var:hb_creditor value = -70 }
			if = {
				limit = { owes_obligation_to = var:hb_creditor }
				set_owes_obligation_to = { country = var:hb_creditor setting = no }
			}
		}
		if = {
			limit = { has_variable = hb_creditor }
			remove_variable = hb_creditor
		}
		every_country = {
			limit = {
				country_rank = rank_value:great_power
				NOT = { this = scope:hb_me }
			}
			change_relations = { country = scope:hb_me value = -25 }
		}
		if = {
			limit = { has_modifier = hb_m_blockade }
			remove_modifier = hb_m_blockade
		}
		add_modifier = { name = hb_m_blockade months = 60 is_decaying = yes }
		hb_st_short = { V = 6 }
		set_variable = { name = hb_fdebt value = 0 }
		set_variable = { name = hb_scar value = 60 }
		set_variable = { name = hb_cred value = { value = var:hb_cred max = 10 } }
		set_variable = { name = hb_lockout value = 1 months = 120 }
		change_variable = { name = hb_shock_conf add = -8 }
		hb_st_mods = yes
	}
}
# 认账：外国人松一口气；代价是照旧付息，押出去的海关也还押着
hb_st_regime_honor = {
	if = {
		limit = { hb_can_repudiate = yes }
		change_variable = { name = hb_cred add = 3 }
		clamp_variable = { name = hb_cred min = 0 max = 100 }
		if = {
			limit = { has_variable = hb_creditor }
			change_relations = { country = var:hb_creditor value = 10 }
		}
	}
}
''')
e = inb(e, "hb_st_lender", "				NOT = { exists = var:hb_creditor }\n", "				NOT = { exists = var:hb_creditor }\n				var:hb_creditor = this\n")
o = block(e, "hb_st_lender")
e = e.replace(o, o[:-2] + '''	if = {	# 旧债主没了，债权转到别家洋行手里
		limit = {
			var:hb_fdebt > 1
			NOT = { has_variable = hb_creditor }
			has_variable = hb_lender
		}
		set_variable = { name = hb_creditor value = var:hb_lender }
	}
}
''', 1)

# ---- 付息 ----
e = inb(e, "hb_st_service", "	save_scope_value_as = { name = hb_due value = hb_sv_service }\n", '''	if = {	# 指令经济：息钱只记进存折
		limit = { hb_st_plan = yes }
		hb_st_pay_people = { AMT = hb_bi }
		save_scope_value_as = { name = hb_bi value = 0 }
	}
	save_scope_value_as = { name = hb_fl value = { value = scope:hb_fi divide = hb_sv_fxrate } }
	save_scope_value_as = { name = hb_due value = { value = scope:hb_bi add = scope:hb_fl } }
''')
e = inb(e, "hb_st_service", "			hb_st_pay = { AMT = hb_due }\n			add_investment_pool = scope:hb_bi\n", "			hb_st_pay = { AMT = hb_fl }\n			hb_st_pay_people = { AMT = hb_bi }\n")
e = inb(e, "hb_st_service", "			hb_st_pay = { AMT = hb_back }\n			add_investment_pool = scope:hb_back\n", "			hb_st_pay_people = { AMT = hb_back }\n")
e = inb(e, "hb_st_war", "				hb_st_pay = { AMT = hb_wb }\n				add_investment_pool = scope:hb_wb\n", "				hb_st_pay_people = { AMT = hb_wb }\n")

# ---- 印钞：指令经济下是向官银行透支，物价被管住，毛病出在货架上 ----
e = inb(e, "hb_st_print", "	change_variable = {\n		name = hb_shock_infl\n		add = {\n			value = var:hb_printed", "	save_scope_value_as = {\n		name = hb_push\n		value = {\n			value = var:hb_printed")
e = inb(e, "hb_st_print", "			max = 8\n		}\n	}\n", '''			max = 8
		}
	}
	if = {
		limit = { hb_st_plan = yes }
		hb_st_short = { V = scope:hb_push }
		change_variable = { name = hb_shock_infl add = { value = scope:hb_push multiply = 0.2 } }
	}
	else = {
		change_variable = { name = hb_shock_infl add = scope:hb_push }
	}
''')
e = inb(e, "hb_do_default", "			add = var:hb_arrears\n			multiply = 0.7\n", "			add = var:hb_arrears\n			add = var:hb_frozen\n			multiply = 0.7\n")
e = inb(e, "hb_do_default", "	change_variable = { name = hb_warbond multiply = 0.3 }\n", "	change_variable = { name = hb_warbond multiply = 0.3 }\n	change_variable = { name = hb_frozen multiply = 0.3 }\n")
for a, line, k in (("buy", "		hb_st_pay_people = { AMT = hb_x }\n", 1), ("sell", "			hb_st_from_people = { AMT = hb_x }\n", -3)):
    o = re.search(rf"(?ms)^hb_act_granary_{a} = .*?^\}}\n", e).group(0)
    e = e.replace(o, rep(o, line, line + line[:len(line) - len(line.lstrip())] + f"hb_st_short = {{ V = {k} }}\n"), 1)
e = inb(e, "hb_st_ai_big", "			var:hb_std = 3\n			var:hb_infl < 8\n", "			OR = {\n				var:hb_std = 3\n				hb_st_plan = yes\n			}\n			var:hb_infl < 8\n")

# ---- 条件 ----
n_can = 0
for name in re.findall(r"(?m)^(hb_can_\w+) = \{\n	has_variable = hb_(?:st|lk)_ready\n", t):
    o = block(t, name); a, b, c = o.split("\n", 2); n_can += 1
    add = tip("hb_tt_center", "hb_st_anar = no")
    if name in ("hb_can_issue_bond", "hb_can_repay_bond"): add += tip("hb_tt_notplan", "hb_st_plan = no")
    t = t.replace(o, f"{a}\n{b}\n{add}{c}", 1)
for x in ("debt", "gran"):
    t = rep(t, f"hb_can_del_{x} = {{ has_variable = hb_lk_ready }}\n", f"hb_can_del_{x} = {{\n	has_variable = hb_lk_ready\n" + tip("hb_tt_center", "hb_st_anar = no") + "}\n")
t = inb(t, "hb_cannot_pay", "	has_variable = hb_st_ready\n", "	has_variable = hb_st_ready\n	hb_st_anar = no\n")
t += '''# 路线。内核给的当月生效开关：hb_pool_off 投资池已被引擎禁用（指令经济），hb_no_center 没有国库中枢（无政府）；没有这两个变量就当寻常朝廷
hb_st_plan = {
	has_variable = hb_pool_off
	var:hb_pool_off = 1
}
hb_st_anar = {
	has_variable = hb_no_center
	var:hb_no_center = 1
}
hb_can_repudiate = {	# 有外债可勾
	has_variable = hb_st_ready
	hb_st_anar = no
	var:hb_fdebt > 1
}
hb_st_ai_repudiates = {	# AI 公社：债重就不认，债轻不值得得罪列强
	hb_can_repudiate = yes
	hb_sv_fdebt_local > { value = hb_sv_gdp multiply = 0.05 }
}
'''

# ---- 数值、修正、文字 ----
v = inb(v, "hb_sv_service", "	add = hb_sv_bond_interest\n", "	if = {	# 指令经济下内债利息只记存折，不出库\n		limit = { hb_st_plan = no }\n		add = hb_sv_bond_interest\n	}\n")
v = inb(v, "hb_sv_bond_newrate", "	min = 2\n	max = 30\n", "	if = {	# 指令经济：官定三厘\n		limit = { hb_st_plan = yes }\n		value = 3\n	}\n	min = 2\n	max = 30\n")
v = inb(v, "hb_sv_gran_sellgain", "	max = hb_sv_room\n	max = {	# 买粮的人掏多少，国库才收多少\n		value = investment_pool\n		multiply = 0.5\n		min = 0\n	}\n", '''	if = {	# 买粮的人掏多少，国库才收多少
		limit = { hb_st_plan = yes }
		max = var:hb_frozen
	}
	else = {
		max = hb_sv_room
		max = {
			value = investment_pool
			multiply = 0.5
			min = 0
		}
	}
''')
v = inb(v, "hb_sv_load", "	add = var:hb_arrears\n", "	add = var:hb_arrears\n	if = {\n		limit = { has_variable = hb_frozen }\n		add = var:hb_frozen\n	}\n")
v += '''hb_sv_frozen_push = {	# 存折每厚产值一成，每月多推 0.1 短缺，至多 0.5
	value = 0
	if = {
		limit = { has_variable = hb_frozen }
		add = var:hb_frozen
	}
	divide = hb_sv_gdp
	max = 0.5
}
'''
m += '''hb_m_blockade = {	# 不认外债，列强封港断贷，五年慢慢松
	icon = gfx/interface/icons/timed_modifier_icons/modifier_flag_negative.dds
	state_trade_advantage_mult = -0.4
	state_trade_capacity_mult = -0.3
	country_prestige_mult = -0.1
}
'''
for k, val in {
    "hb_tt_center": "国库中枢还在（无政府时无人经管）",
    "hb_tt_notplan": "不是指令经济（民间没有闲钱可买债，朝廷缺钱只能向官银行透支）",
    "hb_m_blockade": "列强封港", "hb_m_blockade_desc": "朝廷不认外债，列强的船不来，洋行的钱也不来。五年里慢慢松动。",
    "HB_FROZEN": "官银行存折", "HB_FROZEN_TT": "#title 官银行存折#!\\n朝廷该付给百姓的钱，记在折子上，有钱也买不到东西。\\n#b 代价：#!折子越厚，排队越长；哪天放开市面，这笔账变成内债，物价跟着一跳。",
    "HB_REPUDIATE": "外债不认了", "HB_REPUDIATE_TT": "#title 外债不认了#!\\n从此不付外国人一文利息，押出去的海关也收回来。\\n#b 代价：#!列强封港断贷，五年才松；十年里没有人肯借钱，朝廷信用见底。",
    "HB_HONOR": "旧账照认", "HB_HONOR_TT": "#title 旧账照认#!\\n洋人松一口气，邦交与信用略好。\\n#b 代价：#!利息照付，海关照押。"}.items(): y = setkey(y, k, val)
save({E: e, T: t, V: v, M: m, Y: y}); print("已并入", MOD, "，加了中枢条件的按钮", n_can, "个")
