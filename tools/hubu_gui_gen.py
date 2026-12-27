# 生成 mod/hubu 的界面文件（柱图与重复行较多，由此统一写出）
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hubu_text import tidy
R=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"mod/hubu"
def w(p,s):
    p=R/p; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(tidy(s) if p.suffix=='.yml' else s,encoding="utf-8-sig",newline="\n")
P="GetPlayer.MakeScope"
V=lambda n:f"{P}.Var('{n}').GetValue"
SV=lambda n:f"{P}.ScriptValue('{n}')"
F=lambda x:f"[FixedPointToFloat({x})]"
G=lambda n,f="IsValid":f"GetScriptedGui('{n}').{f}(GuiScope.SetRoot({P}).End)"
def ind(s,n): return "\n".join("\t"*n+l if l.strip() else l for l in s.strip("\n").split("\n"))

# ---------- 行 ----------
def gauge(k,val,verdict=None,tint=True):
    K=k.upper()
    t='\n\tblockoverride "tint" { hb_gauge_tint = {} }' if tint else ""
    return f'''hb_gauge_row = {{
	tooltip = "HB_G_{K}_TT"
	blockoverride "name" {{ text = "HB_G_{K}" }}
	blockoverride "cold" {{ text = "HB_G_{K}_LO" }}
	blockoverride "hot" {{ text = "HB_G_{K}_HI" }}
	blockoverride "value" {{ value = "{F(SV('hb_ui_g_'+k))}" }}
	blockoverride "number" {{ raw_text = "{val}" }}
	blockoverride "verdict" {{ text = "{verdict or f"[GetPlayer.GetCustom('hb_v_{k}')]"}" }}{t}
}}'''
def step(k,which):
    a=f"{k}_{which}"; t="minus" if which=="down" else "plus"
    return f'''widget = {{
	size = {{ 32 32 }}
	parentanchor = vcenter
	button_icon_{t}_action = {{
		size = {{ 32 32 }}
		onclick = "[{G('hb_ui_'+a,'Execute')}]"
		enabled = "[{G('hb_ui_'+a)}]"
		tooltip = "HB_{a.upper()}_TT"
	}}
}}'''
def lever(k,val,has=None):
    if has: num=f'''textbox = {{
	using = hb_cell_right
	visible = "[{G(has)}]"
	raw_text = "{val}"
}}
textbox = {{
	using = hb_cell_right
	visible = "[Not({G(has)})]"
	text = "HB_NOT_OPEN"
	alpha = 0.6
}}'''
    else: num=f'''textbox = {{
	using = hb_cell_right
	raw_text = "{val}"
}}'''
    return f'''hb_row = {{
	tooltip = "HB_L_{k.upper()}_TT"
	blockoverride "name" {{ text = "HB_L_{k.upper()}" }}
	blockoverride "right" {{
		widget = {{
			size = {{ 200 32 }}
			parentanchor = vcenter
			textbox = {{
				visible = "[{P}.Var('hb_own_{k}').IsSet]"
				position = {{ -80 0 }}
				size = {{ 60 30 }}
				parentanchor = right|vcenter
				align = right|nobaseline
				alpha = 0.7
				text = "HB_OWN"
			}}
{ind(num,3)}
		}}
{ind(step(k,'down'),2)}
{ind(step(k,'up'),2)}
	}}
}}'''
def row(k,body,vis=None,raw=True):
    v=f'\n\tvisible = "{vis}"' if vis else ""
    b=f'raw_text = "{body}"' if raw else f'text = "{body}"'
    return f'''hb_row = {{{v}
	tooltip = "HB_{k.upper()}_TT"
	blockoverride "name" {{ text = "HB_{k.upper()}" }}
	blockoverride "right" {{
		textbox = {{
			using = hb_row_value
			{b}
		}}
	}}
}}'''
def act(a):
    return f'''hb_act_button = {{
	text = "HB_{a.upper()}"
	onclick = "[{G('hb_ui_'+a,'Execute')}]"
	enabled = "[{G('hb_ui_'+a)}]"
	tooltip = "{'HB_UI_' if a[:3]=='gs_' else 'HB_'}{a.upper()}_TT"
}}'''
def acts3(*a):
    return "flowcontainer = {\n\tparentanchor = hcenter\n\tspacing = 8\n\tmargin_top = 10\n\tmargin_bottom = 12\n"+"\n".join(ind(act(x).replace("hb_act_button = {","hb_act_button_third = {"),1) for x in a)+"\n}"
def acts(*a,top=8,bot=0):
    inner="\n".join(ind(act(x),1) for x in a)
    return f'''flowcontainer = {{
	parentanchor = hcenter
	spacing = 10
	margin_top = {top}
	margin_bottom = {bot}
{inner}
}}'''
def header(l,r=None,tip=None):
    if not r: return f'''default_header = {{
	blockoverride "text" {{ text = "{l}" }}
}}'''
    return f'''default_header_2texts = {{
	blockoverride "text1" {{ text = "{l}" }}
	blockoverride "text2" {{
		text = "{r}"
		tooltip = "{tip}"
	}}
	blockoverride "text2_text_size" {{ alpha = 0.8 }}
}}'''
SP='widget = { size = { 10 8 } }'

# ---------- 委派 ----------
def deleg(k,n,key,tip,pk,ptip):
    on=f"And({P}.Var('hb_del_{k}').IsSet, GreaterThanZero_CFixedPoint({V('hb_del_'+k)}))"
    now=lambda i:f"EqualTo_CFixedPoint({V('hb_pol_'+k)}, '(CFixedPoint){i}')"
    b="\n".join(f'''hb_pol_button = {{
	visible = "[Not({now(i)})]"
	text = "{pk.format(i)}"
	onclick = "[{G(f'hb_ui_pol_{k}_{i}','Execute')}]"
	enabled = "[{G(f'hb_ui_pol_{k}_{i}')}]"
	tooltip = "{ptip.format(i)}"
}}
hb_chosen = {{
	visible = "[{now(i)}]"
	size = {{ 88 32 }}
	text = "{pk.format(i)}_ON"
	tooltip = "{ptip.format(i)}"
}}''' for i in range(1,n+1))
    return f'''hb_row = {{
	button_checkbox_label = {{
		parentanchor = left|vcenter
		onclick = "[{G('hb_ui_del_'+k,'Execute')}]"
		enabled = "[{G('hb_ui_del_'+k)}]"
		tooltip = "{tip}"
		blockoverride "checkbox" {{ checked = "[{on}]" }}
		blockoverride "text" {{ text = "{key}" }}
	}}
	blockoverride "right" {{
		flowcontainer = {{
			visible = "[{on}]"
			parentanchor = vcenter
			spacing = 4
{ind(b,3)}
		}}
		textbox = {{
			using = hb_row_value
			visible = "[Not({on})]"
			default_format = ""
			alpha = 0.7
			text = "HB_SELF"
		}}
	}}
}}'''

# ---------- 柱图 ----------
def chart(k,s,f):
    cols=[]
    mx=F(SV(f'hb_ui_{k}max'))
    for n in range(24,0,-1):
        a,b=V(f'hb_h_{s}_{n}'),V(f'hb_h_{f}_{n}')
        cols.append(f'''hb_chart_col = {{
	blockoverride "market" {{ max = "{mx}" value = "{F(a)}" }}
	blockoverride "solid" {{ max = "{mx}" value = "[FixedPointToFloat(Min_CFixedPoint({a}, {b}))]" }}
	blockoverride "fair" {{ max = "{mx}" value = "{F(b)}" }}
}}''')
    c="\n".join(cols); has=G('hb_ui_has_'+k); K=k.upper()
    return f'''hb_chart = {{
	tooltip = "HB_CH_{K}_TT"
	blockoverride "title" {{ text = "HB_CH_{K}" }}
	blockoverride "open" {{ visible = "[{has}]" }}
	blockoverride "shut" {{ visible = "[Not({has})]" }}
	blockoverride "shut_text" {{ text = "HB_SHUT_{K}" }}
	blockoverride "line1" {{ text = "HB_CH_{K}_1" }}
	blockoverride "line2" {{ text = "[GetPlayer.GetCustom('hb_v_gap_{k}')]" }}
	blockoverride "cols" {{
{ind(c,2)}
	}}
}}'''

# ---------- 列强 ----------
def power(i):
    return f'''hb_power_row = {{
	visible = "[{P}.Var('hb_xc_{i}').IsSet]"
	datacontext = "[{P}.Var('hb_xc_{i}').GetCountry]"
	blockoverride "xq" {{ raw_text = "[{V(f'hb_xq_{i}')}|2]" }}
	blockoverride "xd" {{ raw_text = "[{V(f'hb_xd_{i}')}|+=1]%" }}
}}'''

TABS=["gen","mkt","trs","wld"]; ORD=["first","second","third","fourth"]
H=lambda t:f"GetVariableSystem.HasValue('hb_tab', '{t}')"
def tabvis(t): return H(t) if t!="gen" else f"Not(Or(Or({H('mkt')}, {H('trs')}), {H('wld')}))"
def tabs():
    return "\n".join(f'''blockoverride "{n}_button" {{ text = "HB_TAB_{t.upper()}" }}
blockoverride "{n}_button_selected" {{ text = "HB_TAB_{t.upper()}" }}
blockoverride "{n}_button_tooltip" {{ tooltip = "HB_TAB_{t.upper()}_TT" }}
blockoverride "{n}_button_click" {{ onclick = "[GetVariableSystem.Set('hb_tab', '{t}')]" }}
blockoverride "{n}_button_visibility" {{ visible = "[{tabvis(t)}]" }}
blockoverride "{n}_button_visibility_checked" {{ visible = "[Not({tabvis(t)})]" }}''' for t,n in zip(TABS,ORD))
def page(t,name,*parts):
    b="\n".join(ind(p,1) for p in parts)
    return f'''### {name}
flowcontainer = {{
	visible = "[And({P}.Var('hb_phase').IsSet, {tabvis(t)})]"
	using = default_list_position
	direction = vertical
	margin_bottom = 15
{b}
}}'''

gen=page("gen","总览",
 header("HB_H_GAUGES","[GetPlayer.GetCustom('hb_v_lag')]","HB_LAG_TT"),
 gauge("rate",f"[{V('hb_r_rate')}|1]%",tint=False),
 gauge("credit",f"[{V('hb_r_credit')}|0]%"),
 gauge("liq",f"[{V('hb_r_liq')}|0]"),
 gauge("stock",f"[{V('hb_r_stock')}|0]"),
 gauge("infl",f"[{V('hb_r_infl')}|1]%"),
 gauge("conf",f"[{V('hb_r_conf')}|0]"),SP,
 header("HB_H_MEMO"),
 '''flowcontainer = {
	direction = vertical
	parentanchor = hcenter
	margin = { 12 14 }
	textbox = {
		autoresize = yes
		multiline = yes
		minimumsize = { 506 -1 }
		max_width = 506
		align = left|nobaseline
		text = "[GetPlayer.GetCustom('hb_memo')]"
	}
	textbox = {
		visible = "[GetPlayer.MakeScope.Var('hb_did_money').IsSet]"
		autoresize = yes
		margin_top = 4
		alpha = 0.8
		align = left|nobaseline
		text = "[GetPlayer.GetCustom('hb_v_did_money')]"
	}
	textbox = {
		visible = "[GetPlayer.MakeScope.Var('hb_did_debt').IsSet]"
		autoresize = yes
		margin_top = 4
		alpha = 0.8
		align = left|nobaseline
		text = "[GetPlayer.GetCustom('hb_v_did_debt')]"
	}
	textbox = {
		visible = "[GetPlayer.MakeScope.Var('hb_did_gran').IsSet]"
		autoresize = yes
		margin_top = 4
		alpha = 0.8
		align = left|nobaseline
		text = "[GetPlayer.GetCustom('hb_v_did_gran')]"
	}
}''',
 header("HB_H_LEVERS"),
 deleg("money",3,"hb_del_money_n","hb_del_money_d","hb_pol_money_{}_n","hb_pol_money_{}_d"),
 lever("rate",f"[{V('hb_rate')}|1]%"),
 lever("reserve",f"[{V('hb_reserve')}|0]%","hb_ui_has_bank"),
 lever("margin",f"[{V('hb_margin')}|0]%","hb_ui_has_exchange"),
 f'''hb_row = {{
	tooltip = "HB_L_STAT_TT"
	blockoverride "name" {{ text = "HB_L_STAT" }}
	blockoverride "right" {{
		textbox = {{
			using = hb_row_value
			text = "[GetPlayer.GetCustom('hb_v_stat')]"
			margin_right = 6
		}}
{ind(step('stat','up'),2)}
	}}
}}''')

mkt=page("mkt","市面",
 header("HB_H_CHARTS","HB_CHART_KEY","HB_CHART_KEY_TT"),SP,
 f'''flowcontainer = {{
	parentanchor = hcenter
	spacing = 10
{ind(chart('stock','stock','fund'),1)}
{ind(chart('land','land','lfund'),1)}
}}''',SP,
 header("HB_GS"),
 row("gs_val",f"@money![{V('hb_gs_val')}|D]").replace("HB_GS_VAL_TT","HB_GS_TT"),
 row("gs_div",f"@money![{V('hb_gs_div')}|D]"),
 acts3("gs_new","gs_buy","gs_sell"),
 header("HB_H_COMPANIES"),
 '''hb_company_head = {
	visible = "[Not(IsDataModelEmpty(AccessPlayer.GetCompanies))]"
}''',
 '''flowcontainer = {
	parentanchor = hcenter
	direction = vertical
	visible = "[Not(IsDataModelEmpty(AccessPlayer.GetCompanies))]"
	datamodel = "[AccessPlayer.GetCompanies]"
	item = { hb_company_row = {} }
}''',
 row("mk_div",f"@money![{V('hb_mk_div')}|D]",f"[And(Not(IsDataModelEmpty(AccessPlayer.GetCompanies)), {P}.Var('hb_mk_div').IsSet)]"),
 '''empty_state = {
	blockoverride "visible" { visible = "[IsDataModelEmpty(AccessPlayer.GetCompanies)]" }
	blockoverride "fontsize" { using = fontsize_xl }
	blockoverride "text" { text = "HB_NO_COMPANY" }
	blockoverride "hint_visibility" {}
	blockoverride "hint" { text = "HB_MK_NO_COMPANY" }
}''')

isstd=lambda i:f"EqualTo_CFixedPoint({V('hb_std')}, '(CFixedPoint){i}')"
# 正用着的一项：绿底亮字加金边，灰底只留给按不了的
STD="\n".join(f'''	hb_act_button_third = {{
		visible = "[Not({isstd(i)})]"
		text = "HB_STD_{s.upper()}"
		onclick = "[{G('hb_ui_std_'+s,'Execute')}]"
		enabled = "[{G('hb_ui_std_'+s)}]"
		tooltip = "HB_STD_{s.upper()}_TT"
	}}
	hb_chosen = {{
		visible = "[{isstd(i)}]"
		size = {{ 171 36 }}
		text = "HB_STD_{s.upper()}_ON"
		tooltip = "HB_STD_{s.upper()}_TT"
	}}''' for i,s in enumerate(["silver","gold","paper"],1))
pos=lambda n:f"[And({P}.Var('{n}').IsSet, GreaterThanZero_CFixedPoint({V(n)}))]"
trs=page("trs","国库",
 header("HB_H_DEBT"),
 deleg("debt",3,"HB_DEL_DEBT","HB_DEL_DEBT_TT","HB_POL_DEBT_{}","HB_POL_DEBT_{}_TT"),
 gauge("cred",f"[{V('hb_cred')}|0]",tint=False),
 row("bond",f"@money![{V('hb_bond')}|D]"),
 row("warbond",f"@money![{V('hb_warbond')}|D]",pos('hb_warbond')),
 row("bondrate",f"[{V('hb_bondrate')}|1]%"),
 row("fdebt",f"@money![{V('hb_fdebt')}|D]"),
 row("arrears",f"#N @money![{V('hb_arrears')}|D]#!",pos('hb_arrears')),
 acts("issue_bond","repay_bond"),acts("foreign_loan","repay_foreign",bot=12),
 header("HB_H_STD"),
 f'''flowcontainer = {{
	parentanchor = hcenter
	spacing = 8
	margin_top = 10
{STD}
}}
textbox = {{
	visible = "[Or({P}.Var('hb_goldstrain').IsSet, {P}.Var('hb_goldfall').IsSet)]"
	parentanchor = hcenter
	size = {{ 530 30 }}
	margin_top = 6
	align = center|nobaseline
	text = "[GetPlayer.GetCustom('hb_v_gold')]"
}}''',acts("print_money",bot=12),
 header("HB_H_GRAN"),
 deleg("gran",2,"HB_DEL_GRAN","HB_DEL_GRAN_TT","HB_POL_GRAN_{}","HB_POL_GRAN_{}_TT"),
 gauge("gran",f"[{V('hb_gran')}|0]","HB_GRAN_UNIT",tint=False),
 acts("granary_buy","granary_sell"))

wld=page("wld","天下",
 header("HB_H_WORLD"),
 row("fx",f"[{V('hb_fx')}|0]"),
 row("silver","HB_SILVER_V",None,False),
 row("hot",f"[{V('hb_hot')}|1]%"),
 row("wconf","HB_WCONF_V",None,False),SP,
 header("HB_H_POWERS"),
 f'''hb_power_head = {{
	visible = "[{P}.Var('hb_xc_1').IsSet]"
}}''',
 *[power(i) for i in range(1,6)],
 f'''empty_state = {{
	blockoverride "visible" {{ visible = "[Not({P}.Var('hb_xc_1').IsSet)]" }}
	blockoverride "fontsize" {{ using = fontsize_xl }}
	blockoverride "text" {{ text = "HB_NO_POWERS" }}
}}''')

none=f'''empty_state = {{
	blockoverride "visible" {{ visible = "[Not({P}.Var('hb_phase').IsSet)]" }}
	blockoverride "text" {{ text = "HB_NOT_YET" }}
	blockoverride "hint_visibility" {{}}
	blockoverride "hint" {{ text = "HB_NOT_YET_HINT" }}
}}'''

OPEN='''onclick = "[InformationPanelBar.ClosePanel]"
onclick = "[GetVariableSystem.Set('hb_open', 'yes')]"'''
ALIVE="And(GetPlayer.MakeScope.Var('hb_ready').IsSet, And(And(IsInGame, And(Not(IsPauseMenuShown), Not(IsGameOverScreenShown))), And(GetMetaPlayer.GetPlayedOrObservedCountry.IsValid, Not(GetMetaPlayer.IsObserver))))"  # 开局头一个月没有账，先不露面
PANIC=f"GreaterThanOrEqualTo_CFixedPoint({V('hb_phase')}, '(CFixedPoint)4'), LessThanOrEqualTo_CFixedPoint({V('hb_phase')}, '(CFixedPoint)5')"
BUDGET="InformationPanelBar.IsPanelOpen('budget')"
def cell(x,wd,h,al,body): return f'textbox = {{ using = hb_cell position = {{ {x} 0 }} size = {{ {wd} {h} }} align = {al}|nobaseline {body} }}'
gui=f'''# 户部：界面。窗口与原版侧栏面板同框同位，彼此互斥：开了别的面板，户部便收起。
types hubu_types
{{
	### 普通一行：左名右值
	type hb_row = widget {{
		size = {{ 530 40 }}
		parentanchor = hcenter
		using = tooltip_ne
		textbox = {{
			size = {{ 200 30 }}
			parentanchor = left|vcenter
			align = left|nobaseline
			elide = right
			block "name" {{}}
		}}
		flowcontainer = {{
			parentanchor = right|vcenter
			spacing = 6
			block "right" {{}}
		}}
		divider_clean = {{ parentanchor = bottom }}
	}}

	### 刻度：名、冷端、指针条、热端、数、断语
	type hb_gauge_row = widget {{
		size = {{ 530 40 }}
		parentanchor = hcenter
		using = tooltip_ne
		textbox = {{
			size = {{ 84 30 }}
			parentanchor = left|vcenter
			align = left|nobaseline
			block "name" {{}}
		}}
		textbox = {{
			position = {{ 84 0 }}
			size = {{ 24 24 }}
			parentanchor = left|vcenter
			align = center|nobaseline
			using = fontsize_medium
			alpha = 0.9
			block "cold" {{}}
		}}
		widget = {{
			position = {{ 114 0 }}
			size = {{ 214 12 }}
			parentanchor = left|vcenter
			background = {{
				texture = "gfx/interface/progressbar/progressbar_empty.dds"
				spriteType = Corneredtiled
				spriteborder = {{ 4 4 }}
				texture_density = 2
				using = progressbar_texture_properties
			}}
			block "tint" {{}}
			# 正中的刻痕
			icon = {{
				size = {{ 2 100% }}
				parentanchor = center
				texture = "gfx/interface/progressbar/progressbar_center_divider.dds"
			}}
			widget = {{
				size = {{ 100% 100% }}
				background = {{
					texture = "gfx/interface/progressbar/progressbar_frame.dds"
					spriteType = Corneredstretched
					spriteborder = {{ 6 6 }}
					texture_density = 2
					margin = {{ 3 3 }}
				}}
			}}
			progressbar = {{
				size = {{ 100% 100% }}
				noprogresstexture = "gfx/interface/icons/generic_icons/transparent.dds"
				progresstexture = "gfx/interface/icons/generic_icons/transparent.dds"
				direction = horizontal
				skip_initial_animation = yes
				min = 0
				max = 1
				block "value" {{}}
				marker = {{
					icon = {{
						size = {{ 40 20 }}
						parentanchor = vcenter
						widgetanchor = center
						texture = "gfx/interface/progressbar/progressbar_marker.dds"
					}}
				}}
			}}
		}}
		textbox = {{
			position = {{ 334 0 }}
			size = {{ 24 24 }}
			parentanchor = left|vcenter
			align = center|nobaseline
			using = fontsize_medium
			alpha = 0.9
			block "hot" {{}}
		}}
		textbox = {{
			position = {{ -84 0 }}
			size = {{ 78 30 }}
			parentanchor = right|vcenter
			align = right|nobaseline
			default_format = "#variable"
			block "number" {{}}
		}}
		textbox = {{
			size = {{ 76 30 }}
			parentanchor = right|vcenter
			align = right|nobaseline
			fontsize_min = 13
			block "verdict" {{}}
		}}
		divider_clean = {{ parentanchor = bottom }}
	}}
	type hb_gauge_tint = widget {{
		size = {{ 100% 100% }}
		icon = {{
			size = {{ 45% 100% }}
			texture = "gfx/interface/progressbar/progressbar_default.dds"
			spriteType = Corneredtiled
			spriteborder = {{ 4 4 }}
			texture_density = 2
			alpha = 0.6
			modify_texture = {{
				texture = "gfx/interface/masks/fade_horizontal_right.dds"
				spriteType = Corneredstretched
				spriteborder = {{ 0 0 }}
				blend_mode = alphamultiply
			}}
		}}
		icon = {{
			size = {{ 45% 100% }}
			parentanchor = right
			texture = "gfx/interface/progressbar/progressbar_bad.dds"
			spriteType = Corneredtiled
			spriteborder = {{ 4 4 }}
			texture_density = 2
			alpha = 0.6
			modify_texture = {{
				texture = "gfx/interface/masks/fade_horizontal_left.dds"
				spriteType = Corneredstretched
				spriteborder = {{ 0 0 }}
				blend_mode = alphamultiply
			}}
		}}
	}}

	### 图：青灰为市价中有利润撑着的部分，赭色为高出合理价的部分，短线为合理价
	type hb_chart = flowcontainer {{
		direction = vertical
		margin_left = 12
		margin_right = 12
		margin_bottom = 8
		using = tooltip_ne
		background = {{ using = paper_bg }}
		textbox = {{
			size = {{ 240 36 }}
			align = center|nobaseline
			default_format = "#title"
			block "title" {{}}
		}}
		widget = {{
			size = {{ 240 110 }}
			background = {{
				texture = "gfx/interface/graph/graph_frame.dds"
				spriteType = Corneredtiled
				spriteborder = {{ 2 2 }}
				texture_density = 2
				margin = {{ 4 4 }}
				alpha = 0.85
			}}
			flowcontainer = {{
				block "open" {{}}
				block "cols" {{}}
			}}
			textbox = {{
				block "shut" {{}}
				size = {{ 220 90 }}
				parentanchor = center
				align = center|nobaseline
				multiline = yes
				alpha = 0.7
				block "shut_text" {{}}
			}}
		}}
		widget = {{
			size = {{ 240 58 }}
			textbox = {{
				block "open" {{}}
				position = {{ 0 8 }}
				size = {{ 240 24 }}
				align = center|nobaseline
				block "line1" {{}}
			}}
			textbox = {{
				block "open" {{}}
				position = {{ 0 32 }}
				size = {{ 240 24 }}
				align = center|nobaseline
				block "line2" {{}}
			}}
		}}
	}}
	type hb_chart_col = widget {{
		size = {{ 10 110 }}
		hb_bar = {{
			color = {{ 0.64 0.34 0.22 1 }}
			block "market" {{}}
		}}
		hb_bar = {{
			color = {{ 0.36 0.45 0.42 1 }}
			block "solid" {{}}
		}}
		progressbar = {{
			size = {{ 10 110 }}
			direction = vertical
			min = 0
			skip_initial_animation = yes
			noprogresstexture = "gfx/interface/icons/generic_icons/transparent.dds"
			progresstexture = "gfx/interface/icons/generic_icons/transparent.dds"
			block "fair" {{}}
			marker = {{
				icon = {{
					size = {{ 10 2 }}
					texture = "gfx/interface/graph/white.dds"
					color = {{ 0.9 0.85 0.7 0.9 }}
				}}
			}}
		}}
	}}
	type hb_bar = progressbar {{
		position = {{ 1 0 }}
		size = {{ 8 110 }}
		direction = vertical
		min = 0
		skip_initial_animation = yes
		noprogresstexture = "gfx/interface/icons/generic_icons/transparent.dds"
		progresstexture = "gfx/interface/graph/white.dds"
	}}

	### 公司股
	type hb_company_head = widget {{
		size = {{ 530 32 }}
		parentanchor = hcenter
		{cell(48,200,24,'left','text = "HB_CO_NAME" alpha = 0.6')}
		{cell(250,80,24,'right','text = "HB_CO_PX" alpha = 0.6 tooltip = "HB_CO_PX_TT"')}
		{cell(332,80,24,'right','text = "HB_CO_CHG" alpha = 0.6 tooltip = "HB_CO_CHG_TT"')}
		{cell(414,106,24,'right','text = "HB_CO_PPL" alpha = 0.6 tooltip = "HB_CO_PPL_TT"')}
	}}
	type hb_company_row = button {{
		size = {{ 530 44 }}
		using = clean_button
		using = tooltip_ne
		onclick = "[InformationPanelBar.OpenCompanyPanel(Company.Self)]"
		tooltip = "HB_CO_TT"
		icon = {{
			size = {{ 34 34 }}
			position = {{ 4 0 }}
			parentanchor = left|vcenter
			texture = "[Company.GetCompanyType.GetIcon]"
		}}
		{cell(48,200,26,'left','text = "[Company.GetNameNoIcon]"')}
		widget = {{
			visible = "[Company.MakeScope.Var('hb_cpx').IsSet]"
			size = {{ 100% 100% }}
			alwaystransparent = yes
			{cell(250,80,26,'right','default_format = "#variable" raw_text = "[Company.MakeScope.Var(QhbcpxQ).GetValue|0]"').replace('QhbcpxQ',"'hb_cpx'")}
			{cell(332,80,26,'right','raw_text = "[Company.MakeScope.Var(QQ).GetValue|+=1]%"').replace('QQ',"'hb_cchg'")}
			{cell(414,106,26,'right','raw_text = "@money![Company.MakeScope.Var(QQ).GetValue|0]"').replace('QQ',"'hb_cppl'")}
		}}
		textbox = {{
			visible = "[Not(Company.MakeScope.Var('hb_cpx').IsSet)]"
			size = {{ 200 26 }}
			position = {{ -2 0 }}
			parentanchor = right|vcenter
			align = right|nobaseline
			alpha = 0.6
			text = "HB_CO_UNLISTED"
		}}
		divider_clean = {{ parentanchor = bottom }}
	}}

	### 列强
	type hb_power_head = widget {{
		size = {{ 530 32 }}
		parentanchor = hcenter
		{cell(62,112,24,'left','text = "HB_PW_NAME" alpha = 0.6')}
		{cell(176,66,24,'center','text = "HB_PW_PHASE" alpha = 0.6 tooltip = "HB_PW_PHASE_TT"')}
		{cell(244,60,24,'center','text = "HB_PW_STD" alpha = 0.6')}
		{cell(306,62,24,'right','text = "HB_PW_RATE" alpha = 0.6')}
		{cell(370,72,24,'right','text = "HB_PW_XQ" alpha = 0.6 tooltip = "HB_PW_XQ_TT"')}
		{cell(444,84,24,'right','text = "HB_PW_XD" alpha = 0.6 tooltip = "HB_PW_XD_TT"')}
	}}
	type hb_power_row = widget {{
		size = {{ 530 54 }}
		parentanchor = hcenter
		small_flag = {{
			position = {{ 2 0 }}
			parentanchor = left|vcenter
		}}
		{cell(62,112,26,'left','text = "[Country.GetNameNoFlag]"')}
		{cell(176,66,26,'center','text = "[Country.GetCustom(QQ)]"').replace('QQ',"'hb_v_phase'")}
		{cell(244,60,26,'center','text = "[Country.GetCustom(QQ)]"').replace('QQ',"'hb_v_std'")}
		{cell(306,62,26,'right','raw_text = "[Country.MakeScope.Var(QQ).GetValue|1]%"').replace('QQ',"'hb_rate'")}
		{cell(370,72,26,'right','default_format = "#variable" block "xq" {}')}
		{cell(444,84,26,'right','block "xd" {}')}
		divider_clean = {{ parentanchor = bottom }}
	}}

	### 按钮
	type hb_act_button = button {{
		using = default_button_action
		using = tooltip_ne
		size = {{ 260 36 }}
	}}
	type hb_act_button_third = hb_act_button {{
		size = {{ 171 36 }}
	}}
	type hb_pol_button = button {{
		using = default_button_action
		using = tooltip_ne
		size = {{ 88 32 }}
	}}
	type hb_chosen = button {{
		using = default_button_map_interaction
		using = tooltip_ne
		icon = {{
			size = {{ 100% 100% }}
			alwaystransparent = yes
			texture = "gfx/interface/progressbar/progressbar_active_level.dds"
			spriteType = Corneredstretched
			spriteborder = {{ 6 6 }}
			texture_density = 2
		}}
	}}
}}

template hb_cell {{
	parentanchor = left|vcenter
	elide = right
	fontsize_min = 13
}}
template hb_cell_right {{
	size = {{ 100% 30 }}
	parentanchor = right|vcenter
	align = right|nobaseline
	margin_right = 6
	default_format = "#variable"
}}
template hb_row_value {{
	autoresize = yes
	parentanchor = vcenter
	align = right|nobaseline
	default_format = "#variable"
}}

### 入口：平时是旗下一枚小钱，财政面板开着时在它的标题栏里；恐慌时钱上有红叹号
widget = {{
	name = "hb_entry"
	size = {{ 610 200 }}
	parentanchor = left|top
	layer = windows_layer
	alwaystransparent = yes
	visible = "[{ALIVE}]"

	# 开了别的面板，户部便收起
	widget = {{
		size = {{ 1 1 }}
		alwaystransparent = yes
		state = {{
			name = hb_yield
			trigger_when = "[InformationPanelBar.IsAnyPanelOpen]"
			on_start = "[GetVariableSystem.Clear('hb_open')]"
		}}
	}}

	widget = {{
		position = {{ 58 88 }}
		size = {{ 38 38 }}
		visible = "[Not(Or(InformationPanelBar.IsAnyPanelOpen, GetVariableSystem.Exists('hb_open')))]"
		button_icon_round = {{
			size = {{ 100% 100% }}
{ind(OPEN,3)}
			tooltip = "HB_ENTRY_TT"
			using = tooltip_se
			blockoverride "icon" {{ texture = "gfx/interface/icons/generic_icons/coin_icon_13.dds" }}
			blockoverride "icon_size" {{ size = {{ 70% 70% }} }}
		}}
		icon = {{
			visible = "[And({P}.Var('hb_phase').IsSet, And({PANIC}))]"
			size = {{ 22 22 }}
			position = {{ 8 -6 }}
			parentanchor = right|top
			alwaystransparent = yes
			texture = "gfx/interface/icons/generic_icons/warning.dds"
			using = look_at_me_animation_weak
		}}
	}}

	button = {{
		visible = "[{BUDGET}]"
		using = default_button
		size = {{ 80 34 }}
		position = {{ 425 120 }}
{ind(OPEN,2)}
		text = "HB_NAME"
		tooltip = "HB_ENTRY_TT"
		using = tooltip_se
	}}
}}

### 窗口
widget = {{
	name = "hb_window"
	size = {{ 613 100% }}
	parentanchor = left|top
	layer = layer_ingame_menu
	alwaystransparent = yes
	visible = "[And(GetVariableSystem.Exists('hb_open'), {ALIVE})]"

	vbox = {{
		margin_top = 85
		layoutpolicy_horizontal = expanding
		layoutpolicy_vertical = expanding

		default_block_window = {{
			name = "hb_panel"
			blockoverride "window_header_name" {{ text = "HB_TITLE" }}
			blockoverride "header_back_button" {{
				onclick = "[InformationPanelBar.OpenPanel('budget')]"
				tooltip = "HB_BACK_TT"
			}}
			blockoverride "header_close_button" {{ onclick = "[GetVariableSystem.Clear('hb_open')]" }}

			blockoverride "fixed_top" {{
				top_illu = {{
					size = {{ 560 84 }}
					# 底图减淡，免得压字
					blockoverride "image" {{
						background = {{
							texture = "gfx/interface/illustrations/top_illus/top_illu_budget.dds"
							using = top_illu_properties
							alpha = 0.3
						}}
					}}
					flowcontainer = {{
						visible = "[{P}.Var('hb_phase').IsSet]"
						direction = vertical
						parentanchor = center
						tooltip = "HB_PHASE_TT"
						textbox = {{
							parentanchor = hcenter
							autoresize = yes
							align = hcenter|nobaseline
							using = fontsize_xxl
							default_format = "#header"
							text = "[GetPlayer.GetCustom('hb_v_phase_long')]"
						}}
						textbox = {{
							parentanchor = hcenter
							autoresize = yes
							align = hcenter|nobaseline
							max_width = 520
							text = "[GetPlayer.GetCustom('hb_v_phase_line')]"
						}}
					}}
				}}
				tab_buttons = {{
{ind(tabs(),5)}
				}}
				widget = {{ size = {{ 1 10 }} }}
			}}

			blockoverride "scrollarea_content" {{
				flowcontainer = {{
					direction = vertical
					using = default_list_position
{ind(none,5)}
{ind(gen,5)}
{ind(mkt,5)}
{ind(trs,5)}
{ind(wld,5)}
				}}
			}}
		}}
	}}
}}
'''
w("gui/hubu.gui",gui)
w("gui/scripted_widgets/hubu.txt","gui/hubu.gui = hb_window\ngui/hubu.gui = hb_entry\n")

# ---------- 脚本界面 ----------
A="rate_up rate_down reserve_up reserve_down margin_up margin_down stat_up issue_bond repay_bond foreign_loan repay_foreign print_money std_silver std_gold std_paper granary_buy granary_sell del_money del_debt del_gran pol_money_1 pol_money_2 pol_money_3 pol_debt_1 pol_debt_2 pol_debt_3 pol_gran_1 pol_gran_2 gs_new gs_buy gs_sell".split()
s="# 户部按钮：条件与效果都由所属模块定义（hb_can_* 与 hb_act_*），此处只转接\n"
for a in A:
    s+=f'''
hb_ui_{a} = {{
	scope = country
	is_shown = {{ is_player = yes }}
	is_valid = {{ hb_can_{a} = yes }}
	effect = {{ hb_act_{a} = yes }}
}}
'''
s+='''

# 机构是否开办，只供界面判断显隐
hb_ui_has_bank = {
	scope = country
	is_valid = { hb_has_bank = yes }
}
hb_ui_has_exchange = {
	scope = country
	is_valid = { hb_has_exchange = yes }
}
hb_ui_has_stock = {
	scope = country
	is_valid = { hb_has_exchange = yes }
}
hb_ui_has_land = {
	scope = country
	is_valid = { always = yes }
}
'''
w("common/scripted_guis/hb.txt",s)

# ---------- 换算 ----------
def pw(name,src,lo,mid,hi):
    return f'''{name} = {{
	value = {src}
	if = {{
		limit = {{ {src} < {mid} }}
		subtract = {lo}
		divide = {round((mid-lo)*2,4)}
	}}
	else = {{
		subtract = {mid}
		divide = {round((hi-mid)*2,4)}
		add = 0.5
	}}
	min = 0.05	# 留半个指针宽，免得压住两端的字
	max = 0.95
}}
'''
v="# 只供户部界面：把奏报值换算成指针位置（0 最冷，0.5 正常，1 最热），不改任何状态\n"
v+=pw("hb_ui_g_rate","var:hb_r_rate",1,8,20)+'''
# 实业贷款占本国银行家底所能承受的几成：金融越深，同样的贷款越不算多
hb_ui_ratio_credit = {
	value = var:hb_r_credit
	divide = {
		value = var:hb_depth
		multiply = 1.4
		min = 2
	}
	max = 5
}
'''+pw("hb_ui_g_credit","hb_ui_ratio_credit",0,.5,1.1)+pw("hb_ui_g_liq","var:hb_r_liq",0,50,100)
v+=pw("hb_ui_g_infl","var:hb_r_infl",-10,1,20)+pw("hb_ui_g_conf","var:hb_r_conf",0,60,100)+pw("hb_ui_g_cred","var:hb_cred",0,50,100)+pw("hb_ui_g_gran","var:hb_gran",0,12,24)
for k,s_,f in(("stock","stock","fund"),("land","land","lfund")):
    v+=f'''
# 市价是合理价的几倍
hb_ui_ratio_{k} = {{
	value = var:hb_h_{s_}_1
	divide = {{
		value = var:hb_h_{f}_1
		min = 1
	}}
	max = 10
}}
hb_ui_{k}max = {{
	value = 10
'''+"".join(f"\tmin = var:hb_h_{x}_{n}\n" for n in range(1,25) for x in(s_,f))+"\tmultiply = 1.1\n}\n"
v+=pw("hb_ui_g_stock","hb_ui_ratio_stock",0.3,1,2.5)
w("common/script_values/hb_ui.txt",v)

# ---------- 断语 ----------
L={}
def cl(name,items):
    o=f"\n{name} = {{\n\ttype = country\n\trandom_valid = no\n"
    for i,(t,txt) in enumerate(items):
        key=f"{name}_{i}"; L[key]=txt
        tr=f"\n\t\ttrigger = {{ {t} }}" if t else ""
        o+=f"\ttext = {{{tr}\n\t\tlocalization_key = {key}\n\t}}\n"
    return o+"}\n"
c="# 户部界面的断语与奏报，按奏报值取第一条合用的\n"
r=lambda n,op,x:f"var:hb_r_{n} {op} {x}"
c+=cl("hb_v_rate",[(r("rate","<",4),"很低"),(r("rate","<",7),"偏低"),(r("rate","<=",10),"适中"),(r("rate","<",14),"偏高"),("","很高")])
c+=cl("hb_v_credit",[("hb_ui_ratio_credit < 0.2","很少"),("hb_ui_ratio_credit < 0.65","平稳"),("hb_ui_ratio_credit < 0.9","偏热"),("","#N 过热#!")])
c+=cl("hb_v_liq",[(r("liq","<",20),"#N 钱荒#!"),(r("liq","<",40),"钱紧"),(r("liq","<=",60),"平稳"),(r("liq","<=",80),"宽松"),("","泛滥")])
c+=cl("hb_v_stock",[("hb_has_exchange = no","尚未开办"),("hb_ui_ratio_stock < 0.6","#N 贱卖#!"),("hb_ui_ratio_stock < 0.85","偏低"),("hb_ui_ratio_stock <= 1.2","合理"),("hb_ui_ratio_stock <= 1.7","偏贵"),("","#N 虚高#!")])
c+=cl("hb_v_infl",[(r("infl","<",-5),"#N 大跌#!"),(r("infl","<",-1),"微跌"),(r("infl","<=",3),"平稳"),(r("infl","<=",8),"上涨"),("","#N 飞涨#!")])
c+=cl("hb_v_conf",[(r("conf","<",25),"#N 恐慌#!"),(r("conf","<",45),"低落"),(r("conf","<=",70),"尚可"),(r("conf","<=",85),"高涨"),("","狂热")])
c+=cl("hb_v_cred",[("var:hb_cred < 25","#N 无人肯借#!"),("var:hb_cred < 45","勉强"),("var:hb_cred <= 70","尚可"),("","卓著")])
c+=cl("hb_v_stat",[("var:hb_stat < 1","尚未开办"),("var:hb_stat < 2","一等"),("var:hb_stat < 3","二等"),("","三等，已到顶")])
c+=cl("hb_v_std",[("NOT = { has_variable = hb_std }","—"),("var:hb_std < 2","银"),("var:hb_std < 3","金"),("","纸币")])
for k,n,key in(("money",6,"hb_did_money_{}"),("debt",4,"HB_DID_DEBT_{}"),("gran",2,"HB_DID_GRAN_{}")):
    c+=f"\nhb_v_did_{k} = {{\n\ttype = country\n\trandom_valid = no\n"+"".join(f"\ttext = {{"+(f"\n\t\ttrigger = {{ var:hb_did_{k} < {i+1} }}" if i<n else "")+f"\n\t\tlocalization_key = {key.format(i)}\n\t}}\n" for i in range(1,n+1))+"}\n"
c+=cl("hb_v_gold",[("has_variable = hb_goldfall","#N 金子兑不出，已停止兑换#!"),("","#N 金子外流，不得不加息留金#!")])
c+=cl("hb_v_lag",[("var:hb_r_lag < 1","本月奏报"),("var:hb_r_lag < 2","奏报迟一个月"),("var:hb_r_lag < 3","奏报迟两个月"),("","奏报迟三个月")])
PH=["宽松","繁荣","狂热","#N 恐慌#!","#N 清算#!","萧条"]
c+=cl("hb_v_phase",[("NOT = { has_variable = hb_phase }","—")]+[(f"var:hb_phase < {i+2}" if i<5 else "",x) for i,x in enumerate(PH)])
c+=cl("hb_v_phase_long",[(f"{r('phase','<',i+2)}" if i<5 else "",f"市面{x}") for i,x in enumerate(PH)])
c+=cl("hb_v_phase_line",[(f"{r('phase','<',i+2)}" if i<5 else "",x) for i,x in enumerate(["钱好借，肯盖厂的人却还不多。","厂开得多，钱也赚得多，正是好年景。","人人借钱来炒，股价地价都跑在利润前头。","人人要现银，钱庄门口排起长队。","还不上账的铺子一家家关门，厂子贱价易主。","有钱的不敢花，没钱的没活干。"])])
for k in("stock","land"):
    q=f"hb_ui_ratio_{k}"
    c+=cl(f"hb_v_gap_{k}",[(f"{q} < 0.7","#N 远低于合理价#!"),(f"{q} < 0.93","低于合理价"),(f"{q} <= 1.1","与合理价相当"),(f"{q} <= 1.5","高出合理价"),("","#N 远高出合理价#!")])
c+=cl("hb_memo",[
 (r("phase",">=",4)+" "+r("phase","<",5),"各省钱庄挤兑，一日数惊。出银救市可立见其效，然日后商人恃有朝廷兜底，必更敢冒险。请旨定夺。"),
 (r("phase",">=",5)+" "+r("phase","<",6),"欠账的厂铺纷纷出盘，有现银者低价收买。此时减息可少倒几家，只是坏账也清得更慢。"),
 (r("phase",">=",6),"百货滞销，厂主观望，闲银尽藏于窖。非减息或由朝廷先花钱，市面难望起色。"),
 (r("spec",">",25),"钱庄放给炒家的款子月月见涨。臣请提高保证金，迟则恐生挤兑。"),
 ("hb_has_exchange = yes hb_ui_ratio_stock > 1.5","股价已远在利润之上，买的人只问明日有没有人肯出更高的价。"),
 ("hb_ui_ratio_land > 1.5","田价腾贵，富户借钱囤地。田租并未见涨，恐难持久。"),
 (r("infl",">",8),"米价布价月月上涨，小民怨声渐起。加息可以压价，只是工厂借钱也要贵了。"),
 (r("infl","<",-3),"银贵物贱，欠债的人还得一年比一年吃力。"),
 (r("liq","<",30),"市面缺银，好铺子也借不到周转的款子。"),
 ("hb_ui_ratio_credit > 0.9","实业放款已多，好项目所剩无几。再放下去，多半是坏账。"),
 ("var:hb_cred < 35","外间议论朝廷欠账，债票折价才卖得动。请先还旧债，再议新借。"),
 ("var:hb_gran < 2","常平仓存粮将尽，若遇歉收，无以平抑米价。"),
 (r("phase",">=",3),"市面极热，商贾都说这回与往常不同。臣不敢信。"),
 (r("phase",">=",2),"厂子接连开张，工钱见涨。眼下无事，正宜充实仓储，清还旧债。"),
 ("","各省钱价平稳，商民相安，无事可奏。")])
w("common/customizable_localization/hb.txt",c)

# ---------- 文字 ----------
M=lambda n:f"@money![{SV(n)}|D]"
T=dict(
HB_NAME="户部",HB_BACK_TT="去看财政",HB_TITLE="#BOLD 户部#!",HB_ENTRY_TT="#title 户部#!\\n利率、股市、国债、汇率都在这里管。",
HB_NOT_OPEN="尚未开办",HB_NOT_YET="户部正在造册",HB_NOT_YET_HINT="下个月初有第一份奏报。",
HB_TAB_GEN="总览",HB_TAB_GEN_TT="六项刻度、奏报与钱法",HB_TAB_MKT="市面",HB_TAB_MKT_TT="大盘、地价与公司股",HB_TAB_TRS="国库",HB_TAB_TRS_TT="国债、本位制与常平仓",HB_TAB_WLD="天下",HB_TAB_WLD_TT="汇率、银价与列强市面",
HB_PHASE_TT="盛衰大致依次走过：宽松、繁荣、狂热、恐慌、清算、萧条，再回到宽松。所见为奏报，可能迟于实情。",
HB_H_GAUGES="六项刻度",HB_LAG_TT="各省报数要在路上走，见到的是当时的情形。扩充统计衙门，报得更快更准。",
HB_H_MEMO="奏报",HB_H_LEVERS="钱法",
HB_G_RATE="利率",HB_G_RATE_LO="低",HB_G_RATE_HI="高",HB_G_CREDIT="信用",HB_G_CREDIT_LO="缩",HB_G_CREDIT_HI="胀",HB_G_LIQ="流动性",HB_G_LIQ_LO="紧",HB_G_LIQ_HI="松",HB_G_STOCK="股价",HB_G_STOCK_LO="贱",HB_G_STOCK_HI="贵",HB_G_INFL="物价",HB_G_INFL_LO="跌",HB_G_INFL_HI="涨",HB_G_CONF="信心",HB_G_CONF_LO="慌",HB_G_CONF_HI="狂",
HB_G_RATE_TT="#title 利率#!\\n市面借钱一年要付的利钱。\\n\\n#b 走低：#!借钱盖厂、炒股炒地的得利，存钱的吃亏。\\n#b 走高：#!存钱的得利，外国的钱也肯来；欠债的厂主吃亏。",
HB_G_CREDIT_TT="#title 信用#!\\n钱庄银行借给实业的款子，占国内生产总值的比例。\\n\\n#b 走高：#!厂主得利，工人好找活；好项目用完之后，多出来的多半成坏账。\\n#b 走低：#!欠债的急着还钱，厂子不再扩张。",
HB_G_LIQ_TT="#title 流动性#!\\n市面上现钱的松紧，50 为适中。\\n\\n#b 紧：#!有现银的人得利，靠周转过活的商铺吃亏，太紧便会挤兑。\\n#b 松：#!借钱的人得利，闲钱容易去炒股炒地。",
HB_G_STOCK_TT="#title 股价#!\\n大盘指数，开局为 100。指针看的是市价比合理价贵多少，合理价由公司利润和利率算出。\\n\\n#b 偏贵：#!早买的人得利，后买的人接盘。\\n#b 偏贱：#!有现银的人低价收购，产业更集中。",
HB_G_INFL_TT="#title 物价#!\\n一年之内物价涨跌多少。\\n\\n#b 上涨：#!欠债的人得利，朝廷的旧债也变轻；领工钱的和存钱的吃亏。\\n#b 下跌：#!存钱的得利，欠债的越还越重。",
HB_G_CONF_TT="#title 信心#!\\n商人对来年的看法，0 至 100。\\n\\n#b 高：#!肯投资，也容易冒进。\\n#b 低：#!人人藏银不出，减息也未必有用。",
HB_L_RATE="官定利率",HB_L_RATE_TT="#title 官定利率#!\\n朝廷定的利率。市面要过六到十二个月才完全感受到。",
HB_L_RESERVE="准备金率",HB_L_RESERVE_TT="#title 准备金率#!\\n银行每收一百两存款，须留多少两不得放出。留得多，不易挤兑，放款也少。须先研究银行业。",
HB_L_MARGIN="炒股保证金",HB_L_MARGIN_TT="#title 炒股保证金#!\\n买一百两的股票，自己须先出多少两，余下的才许借。须先研究证券交易所。",
HB_L_STAT="统计衙门",HB_L_STAT_TT="#title 统计衙门#!\\n等级越高，奏报越快越准。",
HB_H_CHARTS="近二十四个月",HB_CHART_KEY="短线为合理价",HB_CHART_KEY_TT="每柱一个月，最右是最近一期。\\n短线是利润撑得起的合理价。赭色是市价高出合理价的部分；柱子够不到短线，就是卖得便宜了。",
HB_CH_STOCK="大盘",HB_CH_LAND="土地",HB_CH_STOCK_TT="#title 大盘#!\\n全国工厂合成的股价指数，开局为 100。",HB_CH_LAND_TT="#title 土地#!\\n全国地价指数，开局为 100。",
HB_CH_STOCK_1=f"市价 #variable [{V('hb_h_stock_1')}|0]#!　合理 #variable [{V('hb_h_fund_1')}|0]#!",HB_CH_LAND_1=f"市价 #variable [{V('hb_h_land_1')}|0]#!　合理 #variable [{V('hb_h_lfund_1')}|0]#!",
HB_SHUT_STOCK="尚未开办\\n须先研究证券交易所",HB_SHUT_LAND="尚未开办",
HB_H_COMPANIES="公司股",HB_NO_COMPANY="国内还没有公司",
HB_CO_NAME="公司",HB_CO_PX="股价",HB_CO_PX_TT="上市时为 100",HB_CO_CHG="月涨跌",HB_CO_CHG_TT="比上个月涨跌多少",HB_CO_PPL="每级利润",HB_CO_PPL_TT="名下每一级建筑每周平均赚多少",HB_CO_UNLISTED="尚未挂牌",
HB_CO_TT="#title [Company.GetNameNoIcon]#!\\n合理价：#variable [Company.MakeScope.Var('hb_cfund').GetValue|0]#!\\n账上股款：@money![Company.MakeScope.Var('hb_ccash').GetValue|D]\\n市值：@money![Company.MakeScope.Var('hb_cval').GetValue|D]\\n朝廷占股：#variable [Company.MakeScope.Var('hb_cgs').GetValue|1]%#!\\n\\n#instruction 点击打开公司面板#!",
HB_H_DEBT="国债",HB_BOND="内债",HB_BOND_TT=f"#title 内债#!\\n向本国人借的钱。利息落在本国富户手里。这笔债由户部另记，和顶栏上原版的国债不是一本账。\\n至多可欠 {M('hb_sv_bond_cap')}。",HB_BONDRATE="票息",HB_BONDRATE_TT=f"#title 票息#!\\n内债一年付的利息。朝廷信用越差，票息越高。\\n此刻新发须付 #variable [{SV('hb_sv_bond_newrate')}|1]%#!。",HB_FDEBT="外债",HB_FDEBT_TT=f"#title 外债#!\\n向外国人借的钱，按黄金计。本币贬值，这笔债就变重。\\n按今日汇价，折合 {M('hb_sv_fdebt_local')}。",HB_WARBOND="其中战争债",HB_WARBOND_TT="#title 战争债#!\\n内债里为打仗借的那一部分。",HB_ARREARS="拖欠的利息",HB_ARREARS_TT="#title 拖欠的利息#!\\n到期没付的利息。欠得越久，朝廷信用越坏。",
HB_G_CRED="朝廷信用",HB_G_CRED_LO="坏",HB_G_CRED_HI="好",HB_G_CRED_TT="#title 朝廷信用#!\\n按时还债便升，拖欠、滥印便降。信用低，借钱贵，太低便无人肯借。",
HB_ISSUE_BOND="发内债",HB_REPAY_BOND="还内债",HB_FOREIGN_LOAN="借外债",HB_REPAY_FOREIGN="还外债",HB_PRINT_MONEY="加印钞票",
HB_ISSUE_BOND_TT=f"#title 发内债#!\\n国库立即进银 {M('hb_sv_bond_lot')}，日后按期付息。\\n\\n#b 得利：#!买债票的富户。\\n#b 吃亏：#!等着借钱的厂主，市面的闲钱被朝廷吸走。",
HB_REPAY_BOND_TT=f"#title 还内债#!\\n国库立即出银 {M('hb_sv_repay_lot')}，此后少付利息，朝廷信用上升。\\n\\n#b 得利：#!市面，钱松了。\\n#b 吃亏：#!国库，手头紧了。",
HB_FOREIGN_LOAN_TT=f"#title 借外债#!\\n欠下（按黄金计）{M('hb_sv_floan_lot')}。\\n洋行先扣一成，余下九成按今日汇价折成本币，国库立即实收 {M('hb_sv_floan_cash')}。\\n\\n#b 得利：#!市面，闲钱不受挤占。\\n#b 代价：#!关税押给洋行，还清才赎回，还欠债主国一个人情。按黄金还，本币贬值，债就变重。",
HB_REPAY_FOREIGN_TT=f"#title 还外债#!\\n国库立即出银 {M('hb_sv_frepay_lot')}。本币坚挺时还最合算。\\n\\n#b 得利：#!日后的朝廷，少付利息。\\n#b 代价：#!眼下的国库，手头紧了，银子流到外国。",
HB_PRINT_MONEY_TT=f"#title 加印钞票#!\\n国库立即得钱 {M('hb_sv_print_lot')}，不必付息。\\n\\n#b 代价：#!此后数月物价上涨、本币贬值、朝廷信用受损，吃亏的是领工钱和存钱的人。",
HB_H_STD="本位制",HB_STD_SILVER="银本位",HB_STD_GOLD="金本位",HB_STD_PAPER="纸币",
HB_STD_SILVER_TT="#title 银本位#!\\n本币随银价起落。\\n\\n#b 得利：#!银贱时，做出口的好卖货。\\n#b 代价：#!银贱时外债变重、洋货变贵，朝廷管不了银价。",
HB_STD_GOLD_TT="#title 金本位#!\\n本币钉住黄金，对金本位各国汇率稳定。\\n\\n#b 得利：#!洋行与借外债的人，借钱便宜。\\n#b 代价：#!金子外流时只能加息，厂主跟着吃苦，自己做不了主。",
HB_STD_PAPER_TT="#title 纸币#!\\n不再兑银兑金，国库遇急可以加印。\\n\\n#b 得利：#!国库与欠债的人。\\n#b 代价：#!领工钱和存钱的人，滥印则物价飞涨、本币大跌。",
HB_H_GRAN="常平仓",HB_G_GRAN="存粮",HB_G_GRAN_LO="空",HB_G_GRAN_HI="满",HB_GRAN_UNIT="个月",HB_G_GRAN_TT="#title 常平仓#!\\n存粮够京师与灾区吃几个月，最多 24。每月有仓储、霉烂，也有人偷。",
HB_GRANARY_BUY="买粮入仓",HB_GRANARY_SELL="开仓放粮",HB_GS_VAL="朝廷持股现值",HB_GS_DIV="本月分红",HB_GS_DIV_TT="朝廷持股这个月分到的钱，直接进国库。\\n历来净投入 @money!["+V("hb_gs_cost")+"|D]。",HB_SELF="亲理",HB_OWN="亲定",
HB_GRANARY_BUY_TT=f"#title 买粮入仓#!\\n国库出银 {M('hb_sv_gran_buycost')}，市面粮价略涨。\\n\\n#b 得利：#!种粮的。\\n#b 吃亏：#!买粮吃的。",
HB_GRANARY_SELL_TT=f"#title 开仓放粮#!\\n卖出存粮，压低粮价，国库收回 {M('hb_sv_gran_sellgain')}。\\n\\n#b 得利：#!买粮吃的。\\n#b 吃亏：#!种粮的。",
HB_H_WORLD="行市",HB_FX="本币值多少黄金",HB_FX_TT="#title 本币值多少黄金#!\\n开局为 100，跌就是贬值。贬值时出口好卖，进口和外债变贵。",
HB_SILVER="世界银价",HB_SILVER_TT="#title 世界银价#!\\n一份银值多少金，开局为 100。用银的国家，本币随它起落。",HB_HOT="热钱",HB_HOT_TT="#title 热钱#!\\n外国人放在本国、随时可以抽走的钱，占国内生产总值的比例。来时市面宽松，一有风吹草动便一齐走。",HB_WCONF="世界信心",HB_WCONF_TT="#title 世界信心#!\\n各大国商人的信心，0 至 100。大跌时，别国的恐慌会传过来。",
HB_SILVER_V="[GetGlobalVariable('hb_silver').GetValue|0]",HB_WCONF_V="[GetGlobalVariable('hb_w_conf').GetValue|0]",
HB_H_POWERS="列强",HB_NO_POWERS="各国行情尚未报到",HB_PW_NAME="国家",HB_PW_PHASE="市面",HB_PW_PHASE_TT="该国走到盛衰的哪一步",HB_PW_STD="本位",HB_PW_RATE="利率",HB_PW_XQ="牌价",HB_PW_XQ_TT="该国货币一单位，合本币多少",HB_PW_XD="年涨跌",HB_PW_XD_TT="近十二个月，本币对该国货币涨跌多少。正为本币升值。",
)
for a,(t,b) in dict(
 rate_up=("加息","官定利率提高一个百分点，每月只能动一次，六到十二个月后见效。\\n\\n#b 得利：#!存钱的人，物价和汇率也稳。\\n#b 吃亏：#!欠债的厂主，扩张放慢。"),
 rate_down=("减息","官定利率降低一个百分点，每月只能动一次，六到十二个月后见效。\\n\\n#b 得利：#!厂主与炒家。\\n#b 吃亏：#!存钱的人；热钱可能外流，本币承压。"),
 reserve_up=("提高准备金","准备金率提高五个百分点，市面当月就紧。\\n\\n#b 得利：#!存户，银行不易挤兑。\\n#b 吃亏：#!等着借钱的厂主。"),
 reserve_down=("降低准备金","准备金率降低五个百分点，市面当月就松。\\n\\n#b 得利：#!厂主。\\n#b 吃亏：#!存户，一旦挤兑银行更撑不住。"),
 margin_up=("提高保证金","保证金提高十个百分点，当月见效，炒作降温。\\n\\n#b 得利：#!后来的买家。\\n#b 吃亏：#!已经借钱入市的人，可能被迫抛售。"),
 margin_down=("降低保证金","保证金降低十个百分点，当月见效，股价受推动。\\n\\n#b 得利：#!持股的人。\\n#b 吃亏：#!日后接盘的人，跌起来更狠。"),
 stat_up=("扩充统计衙门",f"国库立即出银 {M('hb_stat_cost')}，此后常年多占官僚力。下月起奏报更快更准。\\n\\n#b 代价：#!从前瞒下的坏账会露出来，商人信心要挫一挫。")).items():
    T[f"HB_{a.upper()}_TT"]=f"#title {t}#!\\n{b}"
WHY=lambda n:f"[AddTextIf(Not({G(n)}), Concatenate('\\n\\n', {G(n,'IsValidTooltip')}))]"
for a in A[:17]: T[f"HB_{a.upper()}_TT"]+=WHY('hb_ui_'+a)
for a in("gs_new","gs_buy","gs_sell"): T[f"HB_UI_{a.upper()}_TT"]=f"$HB_{a.upper()}_TT$"+WHY("hb_ui_"+a)
T.update(L)
w("localization/simp_chinese/replace/hb_ui_l_simp_chinese.yml",'l_simp_chinese:\n # 按钮变灰的原因：引擎自带的“!X!”换成原版的红叉\n TRIGGER_LINE_BLOCKER: "#R @red_cross!$TEXT$#!"\n')
for k in ["HB_STD_SILVER","HB_STD_GOLD","HB_STD_PAPER","HB_POL_DEBT_1","HB_POL_DEBT_2","HB_POL_DEBT_3","HB_POL_GRAN_1","HB_POL_GRAN_2","hb_pol_money_1_n","hb_pol_money_2_n","hb_pol_money_3_n"]: T[k+"_ON"]=f"#variable ${k}$#!"  # 正用着的一项，字加亮
w("localization/simp_chinese/hb_ui_l_simp_chinese.yml","l_simp_chinese:\n"+"".join(f' {k}: "{x}"\n' for k,x in T.items()))
