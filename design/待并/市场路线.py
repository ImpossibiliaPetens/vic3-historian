# 路线适配（规格 §18），作用于一份 hubu 目录：python patch2.py <hubu 目录>
import sys
M = sys.argv[1] + '/common/'


def rd(f): return open(M + f, encoding='utf-8-sig').read()


def wr(f, x):
    assert x.count('{') == x.count('}')
    open(M + f, 'w', encoding='utf-8-sig', newline='\n').write(x)


t = rd('scripted_effects/hb_market.txt')


def r(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a)
    t = t.replace(a, b)


r('''		limit = { has_variable = hb_cage var:hb_cage >= 6 }
		hb_mk_finance = yes''', '''		limit = { has_variable = hb_cage var:hb_cage >= 6 scope:hb_c = { hb_mk_open = yes } }
		hb_mk_finance = yes''')
r('''				multiply = 0.1
				if = {
					limit = { scope:hb_c = { hb_has_exchange = no } }''', '''				multiply = 0.1
				if = {
					limit = { scope:hb_c = { has_variable = hb_k_mkt } }
					multiply = scope:hb_c.var:hb_k_mkt
				}
				if = {
					limit = { scope:hb_c = { hb_has_exchange = no } }''')
r('''	set_variable = { name = hb_stock value = { value = var:hb_fund multiply = var:hb_heat } }
''', '''	set_variable = { name = hb_stock value = { value = var:hb_fund multiply = var:hb_heat } }
	if = {	# 停市：不成交，价就挂在合理价上
		limit = { hb_mk_open = no }
		set_variable = { name = hb_stock value = var:hb_fund }
	}
''')
r('''		else = { set_variable = { name = hb_cpx value = { value = var:hb_cfund multiply = var:hb_cheat min = 1 max = 8000 } } }
''', '''		else = {
			if = {
				limit = { scope:hb_c = { hb_mk_open = no } }
				set_variable = { name = hb_cheat value = 1 }
			}
			set_variable = { name = hb_cpx value = { value = var:hb_cfund multiply = var:hb_cheat min = 1 max = 8000 } }
		}
''')
r('''			max = { value = investment_pool multiply = 0.05 min = 0 }
			max = hb_sv_room
			min = 0
		}
	}
	set_variable = { name = hb_gs_div''', '''			max = { value = investment_pool multiply = 0.05 min = 0 }
			max = hb_sv_room
			if = { limit = { hb_mk_open = no } value = 0 }
			min = 0
		}
	}
	set_variable = { name = hb_gs_div''')
r('''		limit = { local_var:hb_x > 1 }
		add_investment_pool = local_var:hb_x
''', '''		limit = { local_var:hb_x > 1 }
		hb_mk_home = yes
''')
r('		set_variable = { name = hb_mk_jobs value = 0 }		# 在建几处\n',
  '		set_variable = { name = hb_mk_jobs value = 0 }		# 在建几处\n'
  '		set_variable = { name = hb_mk_void value = 0 }		# 停市时民间持股的市值\n'
  '		set_variable = { name = hb_mk_evap value = 0 }		# 本月没处可放、蒸发的钱\n'
  '		set_variable = { name = hb_mk_insider value = 0 }	# 重开时内部人拿走几成\n')
r('subtract = local_var:hb_chk }', 'add = var:hb_mk_evap subtract = local_var:hb_chk }')
r('	set_local_variable = { name = hb_tre value = 0 }		# 本月由市场流进国库的\n',
  '	set_local_variable = { name = hb_tre value = 0 }		# 本月由市场流进国库的\n'
  '	set_variable = { name = hb_mk_evap value = 0 }\n')
t = t.rstrip() + '''

# ---------- 换制度 ----------
# 无主的钱（hb_x）归谁：民间投资池还在就归它；停用了归国库；国库也装不下的，记作蒸发 hb_mk_evap
hb_mk_home = {
	if = {
		limit = { hb_mk_haspool = yes }
		add_investment_pool = local_var:hb_x
	}
	else = {
		set_local_variable = { name = hb_y value = { value = local_var:hb_x max = hb_sv_room min = 0 } }
		if = {
			limit = { local_var:hb_y > 0 }
			add_treasury = local_var:hb_y
		}
		change_local_variable = { name = hb_tre add = local_var:hb_y }
		change_variable = { name = hb_mk_evap add = { value = local_var:hb_x subtract = local_var:hb_y } }
	}
}
# 停市，内核在换法当月调用。hb_mk_void ＝ 民间持股的市值（镑）：
#   作废：只是账面蒸发，没有一文现银易手；赎买：国债模块照此数发债给持有人。
# 公司账上的股款是真银子，不在 hb_mk_void 里，照 hb_mk_home 归还。
hb_mk_regime_close = {
	save_temporary_scope_as = hb_c
	if = {
		limit = { has_variable = hb_mk_cap has_variable = hb_mk_void }
		set_variable = {
			name = hb_mk_void
			value = {
				value = var:hb_mk_cap
				subtract = { value = var:hb_gs_u multiply = var:hb_stock }
				min = 0
				every_company = {
					limit = { has_variable = hb_cgs }
					add = { value = 100 subtract = var:hb_cgs multiply = var:hb_cval divide = 100 }
				}
			}
		}
		set_variable = { name = hb_mk_evap value = 0 }
		set_local_variable = { name = hb_tre value = 0 }
		set_local_variable = { name = hb_x value = var:hb_mk_cash }
		if = {
			limit = { local_var:hb_x > 0 }
			hb_mk_home = yes
		}
		every_company = {
			limit = { has_variable = hb_ccash }
			set_variable = { name = hb_ccash value = 0 }
			set_variable = { name = hb_cinv value = 0 }
			set_variable = { name = hb_cgs value = 0 }
			if = {
				limit = { has_variable = hb_cjob }
				hb_mk_job_end = yes
			}
		}
		set_variable = { name = hb_mk_cash value = 0 }
		set_variable = { name = hb_gs_u value = 0 }
		set_variable = { name = hb_gs_val value = 0 }
		set_variable = { name = hb_gs_cost value = 0 }
		set_variable = { name = hb_mk_jobs value = 0 }
		set_variable = { name = hb_mk_used value = 0 }
		if = {
			limit = { has_modifier = hb_mod_cobuild }
			remove_modifier = hb_mod_cobuild
		}
	}
}
# 重开：大盘、公司都从 100 重新立基数。hb_mk_insider ＝ 内部人低价拿走几成（%），朝廷信用越差拿得越多
hb_mk_regime_open = {
	if = {
		limit = { has_variable = hb_mk_age }
		set_variable = { name = hb_mk_age value = 0 }
		set_variable = { name = hb_mk_insider value = { value = 60 subtract = { value = var:hb_cred multiply = 0.5 } min = 10 max = 60 } }
		every_company = {
			limit = { has_variable = hb_cage }
			set_variable = { name = hb_cage value = 0 }
		}
	}
}
'''
wr('scripted_effects/hb_market.txt', t)
g = rd('scripted_triggers/hb_market.txt')
g += '''# 法律上准不准买卖股票；投资池还在不在（指令经济下引擎会没收并停用它）
hb_mk_haspool = { NOT = { AND = { has_variable = hb_pool_off var:hb_pool_off = 1 } } }
hb_mk_open = {
	hb_mk_haspool = yes
	NOT = { AND = { has_variable = hb_mkt_open var:hb_mkt_open = 0 } }
}
'''
for k in ('new', 'buy', 'sell'):
    a = 'hb_can_gs_%s = {\n	has_variable = hb_gs_u\n' % k
    assert g.count(a) == 1
    g = g.replace(a, a + '	custom_tooltip = {\n		text = hb_tt_gs_open\n		hb_mk_open = yes\n	}\n')
wr('scripted_triggers/hb_market.txt', g)
Y = sys.argv[1] + '/localization/simp_chinese/hb_market_l_simp_chinese.yml'
y = open(Y, encoding='utf-8-sig').read()
if 'hb_tt_gs_open' not in y:
    open(Y, 'w', encoding='utf-8-sig', newline='\n').write(y.rstrip() + '\n hb_tt_gs_open: "现行法律准许买卖股票"\n')
