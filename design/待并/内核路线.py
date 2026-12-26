"""路线适配（规格 §18）内核部分。用法：python -X utf8 design/待并/内核路线.py <工程根目录>（下有 tools、design、mod/hubu）
顺序：本文件 → 国债路线.py <mod> → 市场路线.py <mod> → hubu_lint.py。对不上就停手，不写半截。"""
import ast, hashlib, re, sys, subprocess
from pathlib import Path
R = Path(sys.argv[1]); M = R / "mod/hubu"; HERE = Path(__file__).resolve().parent
C, T, V, Y = M / "common/scripted_effects/hb_core.txt", M / "common/scripted_triggers/hb_core.txt", M / "common/static_modifiers/hb_core.txt", M / "localization/simp_chinese/hb_core_l_simp_chinese.yml"
rd = lambda p: p.read_text(encoding="utf-8-sig").replace("\r", "")
c, t, v, y = map(rd, (C, T, V, Y))
if "hb_route = {" in c: sys.exit("已经并过了")
def rep(s, a, b, n=1):
    if s.count(a) != n: sys.exit(f"对不上（{s.count(a)} 处，应 {n}）：{a[:90]!r}")
    return s.replace(a, b)

# ---- 双胞胎与译写 ----
if hashlib.sha256((R / "tools/hubu_sim.py").read_bytes().replace(b"\r", b"")).hexdigest()[:16] != "09ca4ffde078f49f": sys.exit("tools/hubu_sim.py 在备稿之后又改过，先把那处改动补进 内核路线_hubu_sim.py")
sim = (HERE / "内核路线_hubu_sim.py").read_text(encoding="utf-8")
g = (R / "tools/hubu_gen.py").read_text(encoding="utf-8").replace("\r", "")
g = rep(g, '    for name, eff, note in (("core",', '    for name, eff, note in (("regime", "hb_regime", "路线：法律定系数，换制度算转轨。先设好 local_var:hb_luck（−1～1）与 hb_law_*；要在 hb_model 之前跑"),\n                            ("core",')
g = rep(g, "hb_sr hb_ss hb_sm（−1、0、1）", "hb_sr hb_ss hb_sm hb_sq（−1、0、1）")
g = g.replace("core()、deputy()、livelihood()", "regime()、core()、deputy()、livelihood()")

# 方程读到的全部国家变量，就是要写进日志的输入
fns = {n.name: n for n in ast.parse(sim).body if isinstance(n, ast.FunctionDef)}
used = {n.attr for f in ("regime", "core") for n in ast.walk(fns[f]) if isinstance(n, ast.Attribute)}
logged = set(re.findall(r"Var\('hb_(\w+)'\)", re.search(r'debug_log = "HBI\|.*', c).group(0)))
more = sorted(used - logged - {"changed", "frag", "forced", "lost", "t_low", "t_mid", "t_up", "k_stat"})
put = lambda k, d=5: f"|{k}=[THIS.GetCountry.MakeScope.Var('hb_{k}').GetValue|{d}]"
head = "[TimeKeeper.GetCurrentDate.GetString]|[THIS.GetCountry.GetNameNoFormatting]"

# ---- 初始化 ----
base = dict(quota=50, drive=0, retreat=0, short=0, r_short=0, fake=0, shock_short=0, poll=0, poll_m=0, comp=0, repud=0, trans=0, t_size=0, t_low=0, t_mid=0, t_up=0, changed=0, pool_off=0, mkt_open=1, no_center=0, d_luck=0)
ks = dict(mkt=1, cred=1, tool=1, plan=0, coop=0, com=0, anar=0, corp=0, leak=0)
S = lambda k, x, n=1: "\t" * n + f"set_variable = {{ name = hb_{k} value = {x} }}\n"
KEEP = "conf spec bad greed infl top".split()  # hb_regime 会顺手改到的刻度
init = "\n# ---- 路线：法律决定哪些部件还在 ----\nhb_route_init = {\n" + "".join(S(k, x) for k, x in base.items()) + "".join(S("k_" + k, x) for k, x in ks.items()) + "".join(S("g_" + k, x) for k, x in ks.items() if k not in ("corp", "leak", "anar"))
init += '''	hb_route_law = yes
	hb_route_gate = yes
	# 一上来就在别的路线上：先空转三年多，让系数走到位；这不是换制度，不算转轨的账，被它动过的刻度事后还原
	if = {
		limit = { OR = { var:hb_law_cmd = 1 var:hb_law_coop = 1 var:hb_law_lf = 1 var:hb_law_com = 1 var:hb_law_anar = 1 var:hb_law_corp = 1 var:hb_law_leak = 1 } }
''' + "".join(S(k, x, 2) for k, x in {"o_" + k: "var:hb_" + k for k in KEEP}.items()) + '''		set_local_variable = { name = hb_luck value = 0 }
		set_variable = { name = hb_n value = 0 }
		while = {
			limit = { var:hb_n < 40 }
			change_variable = { name = hb_n add = 1 }
			hb_regime = yes
		}
''' + "".join(S(k, x, 2) for k, x in {**{k: "var:hb_o_" + k for k in KEEP}, **dict(trans=0, t_size=0, t_low=0, t_mid=0, t_up=0, changed=0)}.items()) + '''	}
}
hb_route_law = {
'''
for k, l in dict(cmd="command_economy", coop="cooperative_ownership", lf="laissez_faire", com="council_republic", anar="anarchy", corp="corporate_state", leak="extraction_economy").items():
    init += S("law_" + k, 0) + f"	if = {{\n		limit = {{ has_law_or_variant = law_type:law_{l} }}\n		set_variable = {{ name = hb_law_{k} value = 1 }}\n	}}\n"
init += '''}
# 当月生效的闸：投资池被引擎停用、准不准买卖股票、国库有没有中枢。各模块都看这三个
hb_route_gate = {
	set_variable = { name = hb_pool_off value = var:hb_law_cmd }
	set_variable = { name = hb_no_center value = var:hb_law_anar }
	set_variable = { name = hb_mkt_open value = 1 }
	if = {
		limit = { OR = { var:hb_law_cmd = 1 var:hb_law_coop = 1 var:hb_law_anar = 1 } }
		set_variable = { name = hb_mkt_open value = 0 }
	}
}
# 每月：看法律变没变，变了先结旧账，再由 hb_regime 算转轨
hb_route = {
	set_local_variable = { name = hb_was_open value = var:hb_mkt_open }
	hb_route_law = yes
	hb_route_gate = yes
	if = {
		limit = { local_var:hb_was_open = 1 var:hb_mkt_open = 0 }
		hb_mk_regime_close = yes
		# 赎买：朝廷发债换旧股；作废：东家一文不得
		if = {
			limit = { var:hb_comp = 1 var:hb_no_center = 0 }
			hb_st_regime_redeem = yes
		}
	}
	else_if = {
		limit = { local_var:hb_was_open = 0 var:hb_mkt_open = 1 }
		hb_mk_regime_open = yes
		# 内部人低价得手，每拿一成，集中度加二
		if = {
			limit = { has_variable = hb_mk_insider }
			set_variable = { name = hb_top value = { value = var:hb_mk_insider multiply = 0.2 add = var:hb_top min = 0 max = 100 } }
		}
	}
	# 公社：外债认不认
	if = {
		limit = { var:hb_law_com = 1 var:hb_g_com = 0 var:hb_no_center = 0 is_ai = yes hb_st_ai_repudiates = yes }
		set_variable = { name = hb_repud value = 1 }
	}
	if = {
		limit = { var:hb_law_com = 1 var:hb_repud = 1 hb_can_repudiate = yes }
		hb_st_regime_repudiate = yes
		set_variable = { name = hb_repud value = 0 }
	}
	else_if = {
		limit = { var:hb_law_com = 1 var:hb_g_com = 0 hb_can_repudiate = yes }
		hb_st_regime_honor = yes
	}
	# 选情：选前讨好人，选后半年才肯收拾
	if = {
		limit = { in_election_campaign = yes }
		set_variable = { name = hb_poll value = 1 }
		set_variable = { name = hb_poll_m value = 6 }
	}
	else_if = {
		limit = { var:hb_poll_m > 0 }
		set_variable = { name = hb_poll value = -1 }
		change_variable = { name = hb_poll_m subtract = 1 }
	}
	else = { set_variable = { name = hb_poll value = 0 } }
}
# 该落到民间的钱（local_var:hb_x，国库已付或该付）：有投资池进投资池；计划之下记进官银行存折
hb_to_people = {
	if = {
		limit = { var:hb_pool_off = 0 }
		add_investment_pool = local_var:hb_x
	}
	else_if = {
		limit = { has_variable = hb_frozen }
		change_variable = { name = hb_frozen add = local_var:hb_x }
	}
}
'''
c = rep(c, "	set_variable = hb_full	#", "	hb_route_init = yes\n	set_variable = hb_full	#")
# 旧存档补值：没有路线变量的，按现行法律就地补齐，不算换制度
c = rep(c, "\n	hb_read = yes\n	hb_world_in = yes\n", """
	# 路线适配之前的旧存档
	if = {
		limit = { NOT = { has_variable = hb_k_mkt } }
		hb_route_init = yes
	}
	if = {
		limit = { has_variable = hb_mk_cap NOT = { has_variable = hb_mk_void } }
		set_variable = { name = hb_mk_void value = 0 }
		set_variable = { name = hb_mk_evap value = 0 }
		set_variable = { name = hb_mk_insider value = 0 }
		# 读档时法律已不许买卖股票：补结一次旧账
		if = {
			limit = { var:hb_mkt_open = 0 }
			hb_mk_regime_close = yes
		}
	}
	hb_read = yes
	hb_world_in = yes
""")
c = rep(c, "\nhb_init_lag = {\n", init + "\nhb_init_lag = {\n")
c = rep(c, "	hb_world_in = yes\n	hb_core = yes\n", "	hb_world_in = yes\n	hb_route = yes\n	hb_core = yes\n")
c = rep(c, "			every_company = { add = 1 }\n			max = 100\n", '''			every_company = { add = 1 }
			max = 100
			# 地主当家的年头，银号开不大
			if = {
				limit = { OR = { has_law_or_variant = law_type:law_traditionalism has_law_or_variant = law_type:law_agrarianism has_law_or_variant = law_type:law_industry_banned } }
				max = 45
			}
''')
c = rep(c, "	# 只有这两个骰子：市价的零碎起伏，和导火索落在哪个月\n", "	# 只有这三个骰子：市价的零碎起伏、导火索落在哪个月、计划之下的年成与调度\n	set_local_variable = { name = hb_luck value = { fixed_range = { min = -1 max = 1 } } }\n")
c = rep(c, "		hb_log_in = yes\n	}\n	hb_model = yes\n", "		set_variable = { name = hb_d_luck value = local_var:hb_luck }\n		hb_log_in = yes\n	}\n	hb_regime = yes\n	hb_model = yes\n")

# ---- 真钱 ----
i = c.index("hb_money = {\n"); j = c.index("\n}\n", i)
body = c[i + len("hb_money = {\n"):j]
c = c[:i] + '''hb_money = {
	if = {
		# 计划之下没有投资池：贷款是拨出来的，只记账
		limit = { var:hb_pool_off = 1 }
		set_variable = { name = hb_flow value = 0 }
		set_variable = { name = hb_lent value = { value = gdp multiply = var:hb_credit multiply = 0.0025 } }
	}
	else = {
''' + "\n".join("\t" + x if x else x for x in body.split("\n")) + "\n	}" + c[j:]
c = rep(c, "value = { value = var:hb_felt subtract = 8 multiply = 0.5 min = -3 max = 6 } }", "value = { value = var:hb_felt subtract = 8 multiply = 0.5 min = -3 max = 6 multiply = { value = 1 subtract = var:hb_k_plan } } }")
c = rep(c, "add = { value = 8 subtract = var:hb_felt multiply = 1.5 } min = -30 max = 15 } }", "add = { value = 8 subtract = var:hb_felt multiply = 1.5 } min = -30 max = 15 subtract = { value = var:hb_k_coop multiply = 25 } } }")
c = rep(c, "	# 统计衙门占用的官力\n", '''	# 没有东家抢着发财，新法子就来得慢；行会也怕新东西
	set_local_variable = { name = hb_v value = { value = var:hb_k_coop multiply = -10 subtract = { value = var:hb_k_corp multiply = 5 } } }
	hb_put = { M = hb_mod_innov }
	# 统计衙门占用的官力
''')
c = rep(c, "	if = {\n		limit = { var:hb_r_liq < 50 }\n", '''	# 下面往上虚报：产量说多，烂账说少，货架空不空只字不提。统计衙门能挤掉一些，见 hb_regime
	set_variable = { name = hb_r_bad value = { value = var:hb_r_bad multiply = { value = 1 subtract = { value = var:hb_fake multiply = 0.005 } } } }
	set_variable = { name = hb_r_conf value = { value = 100 subtract = var:hb_r_conf multiply = 0.003 multiply = var:hb_fake add = var:hb_r_conf } }
	set_variable = { name = hb_r_short value = { value = var:hb_short multiply = { value = 1 subtract = { value = var:hb_fake multiply = 0.006 } } } }
	if = {
		limit = { var:hb_r_liq < 50 }
''')
c = rep(c, "\n# 当月方程的全部输入\n", '\n# 当月方程的全部输入\n')
m = re.search(r'\tdebug_log = "HB\|.*?r_stock=.*?"\n', c).group(0)
c = rep(c, m, m + f'	debug_log = "HBR|{head}' + "".join(put(k, 2) for k in "k_mkt k_cred k_tool k_plan k_coop k_com k_anar k_corp k_leak trans t_size short r_short fake quota drive comp repud poll pool_off mkt_open no_center changed".split()) + '"\n')
m = re.search(r'\tdebug_log = "HBI\|.*"\n', c).group(0)
c = rep(c, m, f'	debug_log = "HBJ|{head}' + "".join(map(put, more + ["d_luck"])) + '"\n' + m)

# ---- 属官、按钮 ----
i = c.index("		if = {\n			limit = { NOT = { has_variable = hb_own_rate } }\n"); j = c.index("		remove_variable = hb_by_clerk\n", i)
old = c[i:j]
c = c[:i] + '''		if = {
			# 计划之下，管钱就是管定额
			limit = { var:hb_pool_off = 1 }
			if = {
				limit = { NOT = { has_variable = hb_own_quota } }
				if = {
					limit = { local_var:hb_sq > 0 hb_can_quota_up = yes }
					hb_act_quota_up = yes
					hb_did_money = { N = 7 }
				}
				else_if = {
					limit = { local_var:hb_sq < 0 hb_can_quota_down = yes }
					hb_act_quota_down = yes
					hb_did_money = { N = 8 }
				}
			}
		}
		else = {
''' + "".join("\t" + x + "\n" for x in old.rstrip("\n").split("\n")) + "		}\n" + c[j:]
c = rep(c, "			limit = { is_player = yes }\n			set_local_variable = { name = hb_x value = { value = fixed_income", "			limit = { is_player = yes var:hb_no_center = 0 }\n			set_local_variable = { name = hb_x value = { value = fixed_income")
c = rep(c, "			add_investment_pool = local_var:hb_x\n			set_local_variable = { name = hb_x value = { value = local_var:hb_x multiply = -1 } }\n			add_treasury = local_var:hb_x\n", '''			hb_to_people = yes
			set_local_variable = { name = hb_x value = { value = local_var:hb_x multiply = -1 } }
			# 记进存折的没有出库，是日后的债
			if = {
				limit = { var:hb_pool_off = 0 }
				add_treasury = local_var:hb_x
			}
''')
c = rep(c, "	add_treasury = { value = hb_stat_cost multiply = -1 }\n	# 开办费发给书吏、印局、脚夫，落回民间\n	add_investment_pool = hb_stat_cost\n", '''	# 开办费发给书吏、印局、脚夫，落回民间
	set_local_variable = { name = hb_x value = hb_stat_cost }
	hb_to_people = yes
	if = {
		limit = { var:hb_pool_off = 0 }
		add_treasury = { value = local_var:hb_x multiply = -1 }
	}
''')
c = rep(c, "# 1 加息 2 降息 3 提准备金 4 降准备金 5 提保证金 6 降保证金；", "# 1 加息 2 降息 3 提准备金 4 降准备金 5 提保证金 6 降保证金 7 加定额 8 减定额；")
c = rep(c, "\n# 不是属官按的，便是主上亲手定的", '''
# 投资定额（只在指令经济）：压得越重，产量越高，料越缺，谎报越多；改一次计划，各厂的料单全乱
hb_act_quota_up = { hb_quota_move = { N = 10 } }
hb_act_quota_down = { hb_quota_move = { N = -10 } }
hb_quota_move = {
	hb_mark_own = { X = quota }
	set_variable = { name = hb_quota value = { value = var:hb_quota add = $N$ min = 10 max = 90 } }
	change_variable = { name = hb_shock_short add = 3 }
	set_variable = { name = hb_cd_quota value = 1 days = 90 }
}
# 停市之前先定：旧股作废还是赎买。赎买则朝廷背一身内债，作废则东家倾家、烂账更多
hb_act_comp = { set_variable = { name = hb_comp value = { value = 1 subtract = var:hb_comp } } }
# 立公社前后，外债认不认；公社一立，当月照办
hb_act_repud = { set_variable = { name = hb_repud value = { value = 1 subtract = var:hb_repud } } }

# 不是属官按的，便是主上亲手定的''')

# ---- 条件 ----
tip = lambda k, b: f"	custom_tooltip = {{\n		text = {k}\n		{b}\n	}}\n"
for n in ("rate_up", "rate_down", "reserve_up", "reserve_down", "margin_up", "margin_down", "stat_up"):
    a = f"hb_can_{n} = {{\n	has_variable = hb_ready\n"
    x = tip("hb_can_tt_center", "NOT = { var:hb_no_center = 1 }")
    if n != "stat_up": x += tip("hb_can_tt_noplan", "NOT = { var:hb_pool_off = 1 }")
    if n[:6] == "margin": x += tip("hb_can_tt_mkt", "NOT = { var:hb_mkt_open = 0 }")
    t = rep(t, a, a + x)
t = rep(t, "hb_can_del_money = { has_variable = hb_del_money }\n", "hb_can_del_money = {\n	has_variable = hb_del_money\n" + tip("hb_can_tt_center", "NOT = { var:hb_no_center = 1 }") + "}\n")
for n, a, k in (("up", "< 90", "max"), ("down", "> 10", "min")):
    t += f"hb_can_quota_{n} = {{\n	has_variable = hb_ready\n" + tip("hb_can_tt_plan", "var:hb_pool_off = 1") + tip("hb_can_tt_quota_cd", "NOT = { has_variable = hb_cd_quota }") + tip("hb_can_tt_quota_" + k, f"var:hb_quota {a}") + "}\n"
t += "# 停市之前才有得选\nhb_can_comp = {\n	has_variable = hb_ready\n" + tip("hb_can_tt_mkt", "var:hb_mkt_open = 1") + "}\n"
t += "hb_can_repud = {\n	has_variable = hb_ready\n	hb_can_repudiate = yes\n}\n"
v += "# 新法子的多少\nhb_mod_innov = {\n	icon = gfx/interface/icons/timed_modifier_icons/modifier_documents_positive.dds\n	country_weekly_innovation_mult = 0.01\n}\n"
for k, x in {
    "hb_mod_innov": "新法子的多少", "hb_mod_innov_desc": "没有东家抢着发财，肯试新机器的人就少；行会定死了价，也没人想改。",
    "hb_can_tt_center": "国库中枢还在", "hb_can_tt_noplan": "不是指令经济（计划之下，利息只是记账）", "hb_can_tt_plan": "行指令经济", "hb_can_tt_mkt": "现行法律准许买卖股票",
    "hb_can_tt_quota_cd": "三个月内没有改过计划", "hb_can_tt_quota_max": "投资定额尚未到九成", "hb_can_tt_quota_min": "投资定额高于一成",
    "hb_did_money_7": "钱法属官加了投资定额。", "hb_did_money_8": "钱法属官减了投资定额。",
    "hb_quota_n": "投资定额", "hb_quota_d": "朝廷下指标，各省去办。定得高，厂子多、产量高。\\n#b 代价：#!料越抢越缺，百姓排队，下面报上来的数越发靠不住。改一次计划，各厂的料单要乱一阵。",
    "hb_comp_n": "旧股怎么办", "hb_comp_0": "作废", "hb_comp_1": "赎买",
    "hb_comp_d": "停市那天，民间手里的股票怎么算。\\n#b 作废的代价：#!东家倾家荡产，欠银号的钱也还不上，烂账一地。\\n#b 赎买的代价：#!朝廷发债换股，往后年年付息。"}.items(): y = y.rstrip("\n") + f'\n {k}: "{x}"\n'

# ---- 登记代价 ----
D = R / "design/代价表.md"; d = D.read_text(encoding="utf-8").replace("\r", "")
rows = '''| `hb_act_quota_up` | 朝廷，产量与厂子都多；做工的有活干 | 买东西要排队的百姓；看奏报的主上，虚数更多 | 改计划当月料单先乱；短缺与虚报一两年内涨上来 | 减定额可以收回，烂账留下 | hb_core.txt hb_quota_move 短缺 +3、冷却 90 天；hb_model.txt hb_regime 的 hb_ts、hb_rot、hb_tf | 代价：料缺、排队、虚报 | 待补：待复查 |
| `hb_act_quota_down` | 排队的百姓 | 停下来的工地与做工的人；产量下来 | 同上 | 加定额可以收回 | 同上；hb_model 的 hb_grant、hb_to | 代价：产量下来，改计划当月料单先乱 | 待补：待复查 |
| `hb_act_comp` | 赎买：旧东家少亏一半，银号少一半烂账；作废：国库不背债 | 赎买：国库年年付息；作废：东家与存户 | 停市当月 | 停市之后不能再改 | hb_route 调 hb_st_regime_redeem；hb_model hb_regime 的 hb_t_up 与 hb_bad | 代价：两头都写明 | 待补：待复查 |
| `hb_act_repud` | 国库不再付外债 | 债主国洋行；本国商路被封五年，十年借不到钱 | 立公社当月 | 不能收回 | hb_route 调 hb_st_regime_repudiate | 代价：封港、断贷 | 待补：待复查 |
'''
a = next(l for l in d.split("\n") if l.startswith("| `hb_act_stat_up`")) + "\n"
d = rep(d, a, a + rows)

for p, s in {C: c, T: t, V: v}.items():
    z = re.sub(r"#.*", "", s)
    if z.count("{") != z.count("}"): sys.exit(f"{p.name} 括号不配 {z.count('{')} {z.count('}')}")
for p, s in {C: c, T: t, V: v, Y: y}.items(): p.write_text(s, encoding="utf-8-sig", newline="\n")
(R / "tools/hubu_sim.py").write_text(sim, encoding="utf-8", newline="\n"); (R / "tools/hubu_gen.py").write_text(g, encoding="utf-8", newline="\n"); D.write_text(d, encoding="utf-8", newline="\n")
subprocess.run([sys.executable, "-X", "utf8", str(R / "tools/hubu_gen.py")], check=True)
