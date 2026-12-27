# 生成 mod/hubu_difang 的“各省”窗口
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hubu_text import tidy
R=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"mod/hubu_difang"
def w(p,s):
    p=R/p; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(tidy(s) if p.suffix=='.yml' else s,encoding="utf-8-sig",newline="\n")
C="GetPlayer.MakeScope"; S="State.MakeScope"
V=lambda n,o=S:f"{o}.Var('{n}').GetValue"
SV=lambda n,o=S:f"{o}.ScriptValue('{n}')"
Q=lambda n,o=S:f"{o}.Var('{n}').IsSet"
G=lambda n,o=S,f="IsValid":f"GetScriptedGui('hb_ui_{n}').{f}(GuiScope.SetRoot({o}).End)"
K=lambda x:f"'(CFixedPoint){x}'"
gt=lambda n,x=0,o=S:f"GreaterThan_CFixedPoint({V(n,o)}, {K(x)})"
eq=lambda n,x,o=S:f"EqualTo_CFixedPoint({V(n,o)}, {K(x)})"
def And(*a): return a[0] if len(a)==1 else f"And({a[0]}, {And(*a[1:])})"
def Or(*a): return a[0] if len(a)==1 else f"Or({a[0]}, {Or(*a[1:])})"
def ind(s,n): return "\n".join("\t"*n+l if l.strip() else l for l in s.strip("\n").split("\n"))
T={}
WHY=lambda n,o:f"[AddTextIf(Not({G(n,o)}), Concatenate('\\n\\n', {G(n,o,'IsValidTooltip')}))]"
W=870; PICK=f"{C}.Var('hb_ui_prov')"

# ---------- 按钮：键、原文字键、说明里补谁得利谁吃亏 ----------
ST=dict(  # 省
 p_transfer=("HB_P_TRANSFER","朝廷，换上来的人先听话","本省百姓，衙门没人办事；被换的那一家"),
 p_audit=("HB_P_AUDIT","国库，也叫各省收敛些","督抚；省库一空，本地差役教习先断粮"),
 p_clean=("HB_P_CLEAN","缴粮的百姓","书办胥吏；国库这半年也少收"),
 p_subsidy=("HB_P_SUBSIDY","本省衙门，和靠衙门吃饭的铺子工匠","国库，也就是各省缴税的人"),
 p_bailout=("HB_P_BAILOUT","放款的钱庄和存户","国库；守本分没借债的省白守了"),
 p_seize=("HB_P_SEIZE","国库，厂利从此归户部","省库与督抚；本省往后少有新厂"),
 p_militia=("HB_P_MILITIA","怕乱的士绅与商户；督抚","朝廷，日后调不动他；出粮的本地人"),
 p_disband=("HB_P_DISBAND","朝廷；省库少一笔饷","被裁的勇丁，和他们回去的那些村子"),
 pm_aid_from=("HB_ACT_PM_AID_FROM","受接济的穷省","本省缴税的人与衙门"),
 pm_aid_to=("HB_ACT_PM_AID_TO","本省衙门与钱庄","出钱的省；路上折掉的那一成，落进经手人手里"),
 pm_aid_stop=("HB_ACT_PM_AID_STOP","出钱的省","受接济的省"),
 pm_lijin_cut=("HB_ACT_PM_LIJIN_CUT","货主、厂子和买日用的百姓","省库，和设卡吃饭的人"),
 pm_rescue=("HB_ACT_PM_RESCUE","本省存户与钱庄","国库；谨慎的钱庄看着冒失的被救"),
 p_veto=("HB_P_VETO","眼下执政的一家","投了票的本省百姓"),
)
CT=dict(  # 国
 keep_up=("HB_KEEP_UP","各省衙门，和本地铺子工匠","国库"),
 keep_down=("HB_KEEP_DOWN","国库","各省衙门；堤坏路坏，最后是当地百姓"),
 goal_out=("HB_GOAL_OUT","厂主与工匠","存钱的人，省债还不上时由他们认亏"),
 goal_calm=("HB_GOAL_CALM","钱庄，和怕折腾的田主","等着找活干的人"),
 del_prov=("HB_DEL_PROV","你，省下工夫","国库，每笔协饷经手刮一成"),
 pol_prov_1=("HB_POL_PROV_1","国库","各省衙门与当地百姓"),
 pol_prov_2=("HB_POL_PROV_2","各省督抚与厂主","国库"),
 pol_prov_3=("HB_POL_PROV_3","穷省","强省，和两头等信的人"),
 p_way_0=("HB_P_WAY_0","督抚那一家","本省别的几家"),
 p_way_1=("HB_P_WAY_1","省库与官家","商人，投资的路少了；亏了是全省缴税的人贴"),
 p_way_2=("HB_P_WAY_2","省库，出小钱分红利","出大头却说了不算的商人"),
 p_way_3=("HB_P_WAY_3","商人","省库；商人不肯去的穷省"),
 p_cap_1=("HB_P_CAP_1","钱庄与存户","穷省，和等着厂子开工的人"),
 p_cap_2=("HB_P_CAP_2","各省照旧周转","遇上赖账时的存户"),
 p_cap_3=("HB_P_CAP_3","督抚、厂主与工匠","钱庄与存户，倒起来亏得更多"),
 p_avoid=("HB_P_AVOID","朝廷","本地百姓，来的官不懂当地事"),
 p_auto=("HB_P_AUTO","执政里势力最大的一家","势力小的几家，和本地出身的人"),
 p_diet=("HB_P_DIET","各省议员，强省最多","国库"),
 pm_aid_pol_0=("HB_ACT_PM_AID_POL_0","富省","穷省"),
 pm_aid_pol_1=("HB_ACT_PM_AID_POL_1","最紧的三省","最宽裕的三省"),
 pm_aid_pol_2=("HB_ACT_PM_AID_POL_2","六个穷省，和经手的人","六个富省"),
 pm_lijin_ban=("HB_ACT_PM_LIJIN_BAN","货主、厂子和买日用的百姓","各省衙门，听话的省吃亏最多"),
 pm_lijin_comp=("HB_ACT_PM_LIJIN_COMP","裁了卡的各省，兵饷不断","国库，每年约出全国产值的 1.1–1.5%"),
 pm_lijin_allow=("HB_ACT_PM_LIJIN_ALLOW","各省衙门","货主、厂子和买日用的百姓"),
)
for i in range(1,5):
    CT[f"f_use_{i}"]=("HB_F_USE","这一派门下的人","别的派和无党的人")
    CT[f"f_split_{i}"]=("HB_F_SPLIT","朝廷，和自立门户的那一位","国库；这一派的头领")
for d,o in((ST,S),(CT,C)):
    for a,(k,x,y) in d.items():
        T[f"HB_UI_{a.upper()}_TT"]=("#title $"+k+"$#!\\n" if k[:6]=="HB_ACT" else "")+f"${k}_TT$\\n#b 得利：#!{x}。\\n#b 吃亏：#!{y}。"+WHY(a,o)
def btn(a,typ="hb_prov_act",vis=None,extra=""):
    o=S if a in ST else C; k=(ST if a in ST else CT)[a][0]
    v=f'\n\tvisible = "[{vis}]"' if vis else ""
    return f'''{typ} = {{{v}{extra}
	text = "{k}"
	onclick = "[{G(a,o,'Execute')}]"
	enabled = "[{G(a,o)}]"
	tooltip = "HB_UI_{a.upper()}_TT"
}}'''
def rowof(*b,top=6,gap=8): return f"flowcontainer = {{\n\tparentanchor = hcenter\n\tspacing = {gap}\n\tmargin_top = {top}\n"+"\n".join(ind(x,1) for x in b)+"\n}"
def col(*b,vis=None): return "flowcontainer = {\n"+(f'\tvisible = "[{vis}]"\n' if vis else "")+"\tdirection = vertical\n\tparentanchor = hcenter\n"+"\n".join(ind(x,1) for x in b)+"\n}"
def head(l,r=None,tip=None):
    if not r: return f'default_header = {{\n\tblockoverride "text" {{ text = "{l}" }}\n}}'
    return f'''default_header_2texts = {{
	blockoverride "text1" {{ text = "{l}" }}
	blockoverride "text2" {{
		text = "{r}"
		tooltip = "{tip}"
	}}
	blockoverride "text2_text_size" {{ alpha = 0.8 }}
}}'''
def tb(text,size=None,al="left",x="",raw=False):
    s=f"size = {{ {size[0]} {size[1]} }} elide = right fontsize_min = 13" if size else "autoresize = yes"
    return f'textbox = {{ {s} align = {al}|nobaseline {"raw_text" if raw else "text"} = "{text}" {x} }}'

# ---------- 左列 ----------
item=f'''button = {{
	datacontext = "[Scope.GetState]"
	visible = "[{Q('hb_p_loy')}]"
	size = {{ 256 54 }}
	using = clean_button
	using = tooltip_ne
	onclick = "[{G('prov_pick',S,'Execute')}]"
	tooltip = "HB_UP_LIST_TT"
	icon = {{
		visible = "[ObjectsEqual(State.Self, {PICK}.GetState.Self)]"
		size = {{ 100% 100% }}
		alwaystransparent = yes
		texture = "gfx/interface/progressbar/progressbar_active_level.dds"
		spriteType = Corneredstretched
		spriteborder = {{ 6 6 }}
		texture_density = 2
	}}
	textbox = {{ position = {{ 12 5 }} size = {{ 150 24 }} align = left|nobaseline elide = right default_format = "#variable" text = "[State.GetNameNoFormatting]" }}
	textbox = {{ position = {{ -12 5 }} parentanchor = right size = {{ 84 24 }} align = right|nobaseline text = "[State.GetCustom('hb_uv_tag')]" }}
	textbox = {{ position = {{ 12 28 }} size = {{ 232 20 }} align = left|nobaseline using = fontsize_medium alpha = 0.75 text = "HB_UP_LIST_SUB" }}
}}'''

# ---------- 右侧：所选的省 ----------
def gauge(k):
    U=k.upper(); tint="" if k=="mood" else '\tblockoverride "tint" { hb_gauge_tint = {} }'  # 民情越高越好，不用冷热两色
    return f'''hb_gauge_row = {{
	tooltip = "HB_UP_G_{U}_TT"
	blockoverride "name" {{ text = "HB_PM_{U}" }}
	blockoverride "cold" {{ text = "HB_UP_{U}_LO" }}
	blockoverride "hot" {{ text = "HB_UP_{U}_HI" }}
	blockoverride "value" {{ value = "[FixedPointToFloat({SV('hb_ui_pg_'+k)})]" }}
	blockoverride "number" {{ raw_text = "[{V('hb_pm_'+k)}|0]" }}
	blockoverride "verdict" {{ text = "[State.GetCustom('hb_uv_{k}')]" }}
{tint}
}}'''
def led(k,var,neg=False,cond=None):
    n=f"Negate_CFixedPoint({V(var)})" if neg else V(var)
    c=f"LessThan_CFixedPoint({V(var)}, {K(0)})" if neg else gt(var)
    return f'''hb_ledger_line = {{
	visible = "[{And(Q(var),c)}]"
	tooltip = "HB_UP_L_{k}_TT"
	blockoverride "name" {{ text = "HB_UP_L_{k}" }}
	blockoverride "num" {{ raw_text = "@money![{n}|D]" }}
}}'''
def ledcol(h,*x): return f'flowcontainer = {{\n\tdirection = vertical\n\tminimumsize = {{ 248 -1 }}\n\t{tb(h,(248,26),"left","alpha = 0.6")}\n'+"\n".join(ind(i,1) for i in x)+"\n}"
def own(k,var): return f'''widget = {{
	size = {{ 128 54 }}
	using = tooltip_ne
	tooltip = "HB_UP_O_{k}_TT"
	textbox = {{ position = {{ 0 6 }} size = {{ 128 24 }} align = center|nobaseline default_format = "#variable" text = "HB_UP_O_{k}_V" }}
	textbox = {{ position = {{ 0 29 }} size = {{ 128 20 }} align = center|nobaseline using = fontsize_medium alpha = 0.7 text = "HB_UP_O_{k}" }}
}}'''
def igicon(var,sz,pos): return f'''icon = {{
	visible = "[{Q(var)}]"
	size = {{ {sz} {sz} }}
	{pos}
	texture = "[{S}.Var('{var}').GetInterestGroup.GetTexture]"
}}'''
def cand(i): return f'''widget = {{
	size = {{ 171 226 }}
	background = {{ using = entry_bg_simple }}
	{ind(igicon(f'hb_p_c{i}_ig',34,'position = { 10 10 }'),1).strip()}
	textbox = {{ position = {{ 52 8 }} size = {{ 112 24 }} align = left|nobaseline default_format = "#variable" text = "[State.GetCustom('hb_v_p_c{i}_name')]" }}
	textbox = {{ position = {{ 52 30 }} size = {{ 112 20 }} align = left|nobaseline using = fontsize_medium alpha = 0.75 elide = right fontsize_min = 12 text = "[{S}.Var('hb_p_c{i}_ig').GetInterestGroup.GetNameNoFormatting]" }}
	textbox = {{ position = {{ 10 58 }} size = {{ 151 74 }} align = left|top|nobaseline multiline = yes using = fontsize_medium text = "[State.GetCustom('hb_v_p_c{i}_type')]" }}
	textbox = {{ position = {{ 10 134 }} size = {{ 151 42 }} align = left|top|nobaseline multiline = yes using = fontsize_medium alpha = 0.75 text = "[State.GetCustom('hb_uv_creed_c{i}')]" }}
	button = {{
		using = default_button_action
		using = tooltip_ne
		size = {{ 151 34 }}
		position = {{ 0 -8 }}
		parentanchor = bottom|hcenter
		text = "HB_UP_PICK"
		onclick = "[{G(f'p_pick_{i}',S,'Execute')}]"
		enabled = "[{G(f'p_pick_{i}')}]"
		tooltip = "HB_UI_P_PICK_{i}_TT"
	}}
}}'''
for i in(1,2,3):
    who="执政的那一家更得势" if i<3 else "本地人，合他们的意"
    bad="没点到的几家；他那一家不看重的行当，往后没人投钱" if i<3 else "朝廷，他不看朝廷脸色，向心 −6；执政的几家"
    T[f"HB_UI_P_PICK_{i}_TT"]=f"#title 点[State.GetCustom('hb_v_p_c{i}_name')]#!\\n即刻到任，任期五年。\\n\\n#b 得利：#!{who}。\\n#b 代价：#!吃亏的是{bad}。"+WHY(f"p_pick_{i}",S)
VAC=Q('hb_p_vac'); SYS1=eq('hb_p_sys',1,C)
AID=Or(Q('hb_pm_to'),Q('hb_pm_from'))
def check(a,on,vis=None):
    k=CT[a][0]; v=f'\n\tvisible = "[{vis}]"' if vis else ""
    return f'''button_checkbox_label = {{{v}
	onclick = "[{G(a,C,'Execute')}]"
	enabled = "[{G(a,C)}]"
	tooltip = "HB_UI_{a.upper()}_TT"
	blockoverride "checkbox" {{ checked = "[{on}]" }}
	blockoverride "text" {{ text = "{k}" }}
}}'''
gov=f'''widget = {{
	visible = "[Not({VAC})]"
	size = {{ 530 92 }}
	parentanchor = hcenter
	using = tooltip_ne
	tooltip = "HB_UP_GOV_TT"
	{ind(igicon('hb_p_ig',52,'position = { 4 18 }'),1).strip()}
	textbox = {{ position = {{ 70 8 }} size = {{ 300 26 }} align = left|nobaseline text = "HB_UP_GOV_1" }}
	textbox = {{ position = {{ 70 34 }} size = {{ 456 24 }} align = left|nobaseline elide = right fontsize_min = 13 text = "HB_UP_GOV_2" }}
	textbox = {{ position = {{ 70 60 }} size = {{ 456 24 }} align = left|nobaseline elide = right fontsize_min = 13 alpha = 0.8 text = "[State.GetCustom('hb_uv_creed')]" }}
	textbox = {{ position = {{ -4 8 }} parentanchor = right size = {{ 150 26 }} align = right|nobaseline alpha = 0.7 text = "HB_UP_TERM" }}
	divider_clean = {{ parentanchor = bottom }}
}}'''
did=f'''hb_row = {{
	visible = "[Not({VAC})]"
	tooltip = "HB_UP_DID_TT"
	blockoverride "name" {{ text = "HB_UP_DID" }}
	blockoverride "right" {{ textbox = {{ using = hb_row_value default_format = "" text = "[State.GetCustom('hb_v_p_did')]" }} }}
}}'''
vac=col(f'textbox = {{ parentanchor = hcenter size = {{ 530 30 }} align = left|nobaseline alpha = 0.8 text = "HB_UP_VAC" }}',rowof(*[cand(i) for i in(1,2,3)],top=0),vis=VAC)
auto=f'''widget = {{
	visible = "[Or({SYS1}, {eq('hb_p_sys',2,C)})]"
	size = {{ 530 44 }}
	parentanchor = hcenter
	{ind(check('p_auto',gt('hb_p_auto',0,C),SYS1),1).strip().replace("button_checkbox_label = {","button_checkbox_label = {"+chr(10)+"		parentanchor = left|vcenter",1)}
	{ind(btn('p_veto',vis=eq('hb_p_sys',2,C)),1).strip().replace("hb_prov_act = {","hb_prov_act = {"+chr(10)+"		parentanchor = left|vcenter",1)}
}}'''
LN="position = { 0 0 }"
prov=f'''flowcontainer = {{
	datacontext = "[{PICK}.GetState]"
	visible = "[And({PICK}.IsSet, {Q('hb_p_loy')})]"
	direction = vertical
	parentanchor = hcenter
	margin_bottom = 130	# 让末几行滚得过底栏的透镜按钮
	widget = {{
		size = {{ 540 66 }}
		parentanchor = hcenter
		textbox = {{ position = {{ 8 2 }} size = {{ 400 34 }} align = left|nobaseline using = fontsize_xl default_format = "#header" text = "[State.GetNameNoFormatting]" }}
		textbox = {{ visible = "[Not({VAC})]" position = {{ 8 36 }} size = {{ 440 24 }} align = left|nobaseline elide = right alpha = 0.85 text = "[State.GetCustom('hb_v_p_say')]" }}
		textbox = {{ visible = "[{VAC}]" position = {{ 8 36 }} size = {{ 440 24 }} align = left|nobaseline elide = right alpha = 0.85 text = "HB_UP_SAY_VAC" }}
		button = {{
			using = default_button
			using = tooltip_ne
			size = {{ 90 32 }}
			position = {{ -6 4 }}
			parentanchor = right
			text = "HB_UP_GOTO"
			tooltip = "HB_UP_GOTO_TT"
			onclick = "[InformationPanelBar.OpenStatePanel(State.AccessSelf)]"
		}}
	}}
{ind(chr(10).join(gauge(k) for k in("liq","biz","land","mood")),1)}
	widget = {{ size = {{ 10 8 }} }}
{ind(head("HB_UP_H_GOV"),1)}
{ind(gov,1)}
{ind(did,1)}
{ind(vac,1)}
{ind(auto,1)}
{ind(head("HB_UP_H_ACT"),1)}
{ind(rowof(btn("pm_rescue","hb_act_button",And(Q('hb_pm_run'),gt('hb_pm_run'))),top=8),1)}
{ind(rowof(btn("p_transfer"),btn("p_audit"),btn("p_clean"),top=8),1)}
{ind(rowof(btn("p_subsidy"),btn("p_bailout"),btn("p_seize"),top=8),1)}
{ind(rowof(btn("p_militia"),btn("p_disband"),btn("pm_aid_from"),top=8),1)}
{ind(rowof(btn("pm_aid_to",vis=Q('hb_pm_pick',C),extra=chr(10)+chr(9)+'datacontext = "[GetPlayer]"'),btn("pm_aid_stop",vis=AID),btn("pm_lijin_cut",vis=And(Q('hb_pm_lijin'),gt('hb_pm_lijin'))),top=8),1)}
	widget = {{ size = {{ 10 12 }} }}
{ind(head("HB_UP_H_LEDGER","HB_UP_PURSE","HB_UP_PURSE_TT"),1)}
	flowcontainer = {{
		parentanchor = hcenter
		spacing = 34
		margin_top = 6
		margin_bottom = 10
{ind(ledcol("HB_UP_IN",led("GOT","hb_p_got"),led("SOLD","hb_p_sold"),led("GAIN","hb_p_gain"),led("LIJIN","hb_pm_lijin_rev"),led("AIDIN","hb_pm_aid_in"),led("COMP","hb_pm_comp"),led("BORROW","hb_p_act",True)),2)}
{ind(ledcol("HB_UP_OUT",led("SPEND","hb_p_out"),led("PAID","hb_p_paid"),led("ACT","hb_p_act"),led("LOSS","hb_p_gain",True),led("AIDOUT","hb_pm_aid_out"),led("RELIEF","hb_pm_relief"),led("REMIT","hb_pm_remit"),led("SAVE","hb_pm_save")),2)}
	}}
{ind(head("HB_UP_H_OWN"),1)}
{ind(rowof(own("SOE","hb_p_soe"),own("SHR","hb_p_shr"),own("WAIT","hb_p_wait"),own("LIEN","hb_p_lien"),top=2,gap=6),1)}
	widget = {{ size = {{ 10 6 }} }}
}}'''

# ---------- 章程 ----------
def seg(a,var,val,wd):
    k=f"HB_UPS_{a.upper()}"; on=eq(var,val,C); T[k+"_ON"]=f"#variable ${k}$#!"
    # 正用着的一项：换成原版的绿底亮字加金边，灰底只留给按不了的
    return f'''hb_pol_button = {{
	visible = "[Not({on})]"
	size = {{ {wd} 34 }}
	text = "{k}"
	onclick = "[{G(a,C,'Execute')}]"
	enabled = "[{G(a,C)}]"
	tooltip = "HB_UI_{a.upper()}_TT"
}}
hb_prov_chosen = {{
	visible = "[{on}]"
	size = {{ {wd} 34 }}
	text = "{k}_ON"
	tooltip = "HB_UI_{a.upper()}_TT"
}}'''
def law(k,body,vis=None,now=None):
    v=f'\n\tvisible = "[{vis}]"' if vis else ""
    n="\n\t"+tb(now,(180,24),"right",'position = { -10 8 } parentanchor = right default_format = "#variable"') if now else ""
    return f'''widget = {{{v}
	size = {{ 416 84 }}
	using = tooltip_ne
	{tb(f"HB_UP_LAW_{k}",(230,24),"left","position = { 10 8 } ")}{n}
	flowcontainer = {{
		position = {{ 10 38 }}
		spacing = 5
{ind(body,2)}
	}}
	divider_clean = {{ parentanchor = bottom }}
}}'''
def segs(var,*x):
    wd=(396-5*(len(x)-1))//len(x); return "\n".join(seg(a,var,v,wd) for a,v in x)
half='''hb_prov_act = {{
	size = {{ 195 34 }}'''
two=lambda *a:"\n".join(btn(x).replace("hb_prov_act = {","hb_prov_act = {\n\tsize = { 195 34 }",1) for x in a)
laws=f'''flowcontainer = {{
	visible = "[{Q('hb_p_ready',C)}]"
	parentanchor = hcenter
	spacing = 14
	margin_top = 4
	flowcontainer = {{
		direction = vertical
{ind(law("DEL",segs("hb_pol_prov",("pol_prov_1",1),("pol_prov_2",2),("pol_prov_3",3))).replace(tb("HB_UP_LAW_DEL",(230,24),"left","position = { 10 8 } "),"widget = { position = { 10 4 } size = { 230 30 } "+check("del_prov",gt("hb_del_prov",0,C)).replace(chr(10)," ")+" }"),2)}
{ind(law("KEEP",two("keep_down","keep_up"),now="HB_UP_KEEP_NOW"),2)}
{ind(law("GOAL",segs("hb_p_goal",("goal_out",1),("goal_calm",2))),2)}
{ind(law("CAP",segs("hb_p_cap",("p_cap_1",1),("p_cap_2",2),("p_cap_3",3))),2)}
	}}
	flowcontainer = {{
		direction = vertical
{ind(law("SYS",check("p_avoid",gt("hb_p_avoid",0,C))+chr(10)+btn("p_diet",vis=eq("hb_p_sys",6,C)),now="[GetPlayer.GetCustom('hb_v_p_sys')]"),2)}
{ind(law("WAY",segs("hb_p_way",("p_way_0",0),("p_way_1",1),("p_way_2",2),("p_way_3",3))),2)}
{ind(law("AID",segs("hb_pm_aid_pol",("pm_aid_pol_0",0),("pm_aid_pol_1",1),("pm_aid_pol_2",2)),Q("hb_pm_ready",C)),2)}
{ind(law("LIJIN",segs("hb_pm_lijin_pol",("pm_lijin_ban",0),("pm_lijin_allow",1)),Q("hb_pm_ready",C)).replace(tb("HB_UP_LAW_LIJIN",(230,24),"left","position = { 10 8 } "),tb("HB_UP_LAW_LIJIN",(230,24),"left","position = { 10 8 } ")+chr(10)+"	widget = { position = { -10 4 } parentanchor = right size = { 130 30 } "+check("pm_lijin_comp",gt("hb_pm_lj_comp",0,C)).replace("button_checkbox_label = {","button_checkbox_label = { parentanchor = right|vcenter",1).replace(chr(10)," ")+" }"),2)}
	}}
}}'''

# ---------- 派系 ----------
def fac(i): return f'''widget = {{
	visible = "[{Q(f'hb_f_{i}_head',C)}]"
	size = {{ 416 150 }}
	background = {{ using = entry_bg_simple }}
	textbox = {{ position = {{ 16 10 }} size = {{ 250 30 }} align = left|nobaseline using = fontsize_large default_format = "#header" text = "HB_UP_F_{i}" }}
	textbox = {{ position = {{ 16 42 }} size = {{ 384 24 }} align = left|nobaseline elide = right alpha = 0.8 text = "HB_UP_F_{i}_HEAD" }}
	textbox = {{ position = {{ 16 66 }} size = {{ 384 24 }} align = left|nobaseline elide = right text = "HB_UP_F_{i}_NUM" }}
	flowcontainer = {{
		position = {{ 16 104 }}
		spacing = 8
{ind(btn(f"f_use_{i}").replace("hb_prov_act = {","hb_prov_act = {"+chr(10)+"	size = { 188 34 }",1),2)}
{ind(btn(f"f_split_{i}").replace("hb_prov_act = {","hb_prov_act = {"+chr(10)+"	size = { 188 34 }",1),2)}
	}}
}}'''
anyf=Or(*[Q(f'hb_f_{i}_head',C) for i in range(1,5)])
facs=col(rowof(fac(1),fac(2),top=10,gap=12),rowof(fac(3),fac(4),top=12,gap=12),f'''empty_state = {{
	blockoverride "visible" {{ visible = "[Not({anyf})]" }}
	blockoverride "fontsize" {{ using = fontsize_xl }}
	blockoverride "text" {{ text = "HB_UP_NOFAC" }}
	blockoverride "hint_visibility" {{}}
	blockoverride "hint" {{ text = "HB_UP_NOFAC_HINT" }}
}}''')
for i in range(1,5):
    v=lambda n:V(f"hb_f_{i}_{n}",C)
    T[f"HB_UP_F_{i}"]=f"[{C}.Var('hb_f_{i}_home').GetState.GetNameNoFormatting]派"
    T[f"HB_UP_F_{i}_HEAD"]=f"领头的是[{C}.Var('hb_f_{i}_head').GetState.GetNameNoFormatting]督抚，[{C}.Var('hb_f_{i}_head').GetState.GetCustom('hb_v_p_name')]"
    T[f"HB_UP_F_{i}_NUM"]=f"占 #variable [{v('n')}|0]#! 省　势力 #variable [{v('pow')}|0]%#!　向心 #variable [{v('loy')}|0]#!"

# ---------- 窗口 ----------
TABS=[("list","first"),("law","second"),("fac","third")]
H=lambda t:f"GetVariableSystem.HasValue('hb_prov_tab', '{t}')"
tv=lambda t:H(t) if t!="list" else f"Not(Or({H('law')}, {H('fac')}))"
tabs="\n".join(f'''blockoverride "{n}_button" {{ text = "HB_UP_TAB_{t.upper()}" }}
blockoverride "{n}_button_selected" {{ text = "HB_UP_TAB_{t.upper()}" }}
blockoverride "{n}_button_tooltip" {{ tooltip = "HB_UP_TAB_{t.upper()}_TT" }}
blockoverride "{n}_button_click" {{ onclick = "[GetVariableSystem.Set('hb_prov_tab', '{t}')]" }}
blockoverride "{n}_button_visibility" {{ visible = "[{tv(t)}]" }}
blockoverride "{n}_button_visibility_checked" {{ visible = "[Not({tv(t)})]" }}''' for t,n in TABS)
def scroll(name,body,wd): return f'''scrollarea = {{
	name = "{name}"
	layoutpolicy_vertical = expanding
	layoutpolicy_horizontal = fixed
	minimumsize = {{ {wd} -1 }}
	maximumsize = {{ {wd} -1 }}
	scrollbarpolicy_horizontal = always_off
	scrollbar_vertical = {{ using = vertical_scrollbar }}
	scrollwidget = {{
{ind(body,2)}
	}}
}}'''
def wide(t,body): return f'''vbox = {{
	visible = "[{tv(t)}]"
	layoutpolicy_horizontal = expanding
	layoutpolicy_vertical = expanding
{ind(scroll("hb_prov_"+t,body,W-6),1)}
}}'''
READY=Q('hb_p_ready',C)
gui=f'''# 各省：窗口叠在户部窗口之上，同框同位，更宽；户部收起，它也收起。没有装“户部”时 hb_open 从不出现，什么也不画
types hubu_prov_types
{{
	type hb_prov_act = button {{
		using = default_button_action
		using = tooltip_ne
		size = {{ 171 36 }}
	}}
	type hb_prov_chosen = button {{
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
	type hb_ledger_line = widget {{
		size = {{ 248 26 }}
		using = tooltip_ne
		textbox = {{
			size = {{ 150 24 }}
			align = left|nobaseline
			block "name" {{}}
		}}
		textbox = {{
			size = {{ 102 24 }}
			parentanchor = right
			align = right|nobaseline
			default_format = "#variable"
			block "num" {{}}
		}}
	}}
}}

### 入口：户部窗口标题栏右边的小按钮
widget = {{
	name = "hb_prov_entry"
	size = {{ 613 200 }}
	parentanchor = left|top
	layer = windows_layer
	alwaystransparent = yes
	visible = "[And(And(IsInGame, And(Not(IsPauseMenuShown), GetMetaPlayer.GetPlayedOrObservedCountry.IsValid)), And(GetVariableSystem.Exists('hb_open'), Not(GetVariableSystem.Exists('hb_prov_open'))))]"
	button = {{
		visible = "[{READY}]"
		using = default_button
		using = tooltip_se
		size = {{ 80 34 }}
		position = {{ 425 120 }}
		text = "HB_UP_NAME"
		tooltip = "HB_UP_ENTRY_TT"
		onclick = "[{G('prov_open',C,'Execute')}]"
		onclick = "[GetVariableSystem.Set('hb_prov_open', 'yes')]"
	}}
}}

### 窗口
widget = {{
	name = "hb_prov_window"
	size = {{ {W+53} 100% }}
	parentanchor = left|top
	layer = layer_ingame_menu
	alwaystransparent = yes
	visible = "[And(And(IsInGame, And(Not(IsPauseMenuShown), GetMetaPlayer.GetPlayedOrObservedCountry.IsValid)), And(GetVariableSystem.Exists('hb_open'), GetVariableSystem.Exists('hb_prov_open')))]"

	vbox = {{
		margin_top = 85
		layoutpolicy_horizontal = expanding
		layoutpolicy_vertical = expanding
		widget = {{
			layoutpolicy_horizontal = expanding
			layoutpolicy_vertical = expanding
			alwaystransparent = no
			allow_outside = yes
			using = sidepanel_filler_bg
			vbox = {{
				using = sidebar_margin
				layoutpolicy_horizontal = preferred
				layoutpolicy_vertical = expanding
				vbox = {{
					using = clickthrough_blocker
					layoutpolicy_horizontal = preferred
					layoutpolicy_vertical = expanding
					background = {{
						using = default_bg
						margin_top = -84
					}}
					background = {{
						spriteType = Corneredtiled
						spriteborder = {{ 10 0 }}
						margin = {{ 3 0 }}
						margin_top = -100
						shaderfile = "gfx/FX/pdxgui_default.shader"
						texture = "gfx/interface/backgrounds/side_frame.dds"
						texture_density = 2
					}}
					widget = {{
						size = {{ {W} 102 }}
						widget = {{
							size = {{ {W+10} 106 }}
							position = {{ 0 -4 }}
							parentanchor = hcenter
							using = sidepanel_top_header
						}}
						textbox = {{
							parentanchor = center
							using = header_font_fancy
							using = header_font_fancy_size
							autoresize = yes
							align = hcenter|nobaseline
							default_format = "#header"
							text = "HB_UP_TITLE"
						}}
						back_button_large = {{
							position = {{ 8 30 }}
							onclick = "[GetVariableSystem.Clear('hb_prov_open')]"
							tooltip = "HB_UP_BACK_TT"
						}}
						close_button_large = {{
							position = {{ -8 30 }}
							parentanchor = right
							onclick = "[GetVariableSystem.Clear('hb_prov_open')]"
							onclick = "[GetVariableSystem.Clear('hb_open')]"
							shortcut = "close_window"
						}}
					}}
					widget = {{
						size = {{ {W-20} 58 }}
						using = tooltip_se
						tooltip = "HB_UP_NATION_TT"
						textbox = {{ position = {{ 0 6 }} parentanchor = hcenter size = {{ {W-40} 26 }} align = center|nobaseline text = "[GetPlayer.GetCustom('hb_v_center')]" }}
						textbox = {{ position = {{ 0 31 }} parentanchor = hcenter size = {{ {W-40} 24 }} align = center|nobaseline alpha = 0.8 text = "HB_UP_NATION" }}
					}}
					tab_buttons = {{
{ind(tabs,6)}
					}}
					widget = {{ size = {{ 1 8 }} }}

					### 各省
					hbox = {{
						visible = "[{tv('list')}]"
						layoutpolicy_horizontal = expanding
						layoutpolicy_vertical = expanding
{ind(scroll("hb_prov_list",f"""flowcontainer = {{
	direction = vertical
	margin = {{ 8 0 }}
	margin_bottom = 150	# 让末几省滚得过左下角的沙漏
	spacing = 3
	datamodel = "[{C}.GetList('hb_p_list')]"
	item = {{
{ind(item,2)}
	}}
}}""",280),6)}
						vertical_divider = {{ layoutpolicy_vertical = expanding }}
{ind(scroll("hb_prov_pane",prov,W-290),6)}
					}}
					### 章程
{ind(wide("law",laws),5)}
					### 派系
{ind(wide("fac",facs),5)}
					widget = {{ size = {{ 10 10 }} }}
				}}
			}}
		}}
	}}
}}

### 户部一收起，各省的开关跟着复位
widget = {{
	name = "hb_prov_reset"
	size = {{ 1 1 }}
	alwaystransparent = yes
	state = {{
		name = hb_prov_yield
		trigger_when = "[Not(GetVariableSystem.Exists('hb_open'))]"
		on_start = "[GetVariableSystem.Clear('hb_prov_open')]"
	}}
}}
'''
w("gui/hubu_prov.gui",gui)
w("gui/scripted_widgets/hubu_prov.txt","gui/hubu_prov.gui = hb_prov_entry\ngui/hubu_prov.gui = hb_prov_window\ngui/hubu_prov.gui = hb_prov_reset\n")

# ---------- 脚本界面 ----------
s='''# “各省”窗口的按钮：条件与效果都由 hb_can_* 与 hb_act_* 定，此处只转接。hb_ui_prov 只记窗口里正看着哪一省
hb_ui_prov_open = {
	scope = country
	is_shown = { is_player = yes }
	effect = {
		if = {
			limit = {
				OR = {
					NOT = { has_variable = hb_ui_prov }
					NOT = { var:hb_ui_prov ?= { owner = root has_variable = hb_p_loy } }
				}
			}
			ordered_scope_state = {
				limit = { is_incorporated = yes has_variable = hb_p_loy }
				order_by = hb_p_sv_listrank
				position = 0
				save_temporary_scope_as = hb_ui_it
				root = { set_variable = { name = hb_ui_prov value = scope:hb_ui_it } }
			}
		}
	}
}
hb_ui_prov_pick = {
	scope = state
	effect = {
		owner = { set_variable = { name = hb_ui_prov value = root } }
	}
}
'''
for a in [*ST,"p_pick_1","p_pick_2","p_pick_3"]: s+=f"hb_ui_{a} = {{\n\tscope = state\n\tis_shown = {{ owner = {{ is_player = yes }} }}\n\tis_valid = {{ hb_can_{a} = yes }}\n\teffect = {{ hb_act_{a} = yes }}\n}}\n"
for a in CT: s+=f"hb_ui_{a} = {{\n\tscope = country\n\tis_shown = {{ is_player = yes }}\n\tis_valid = {{ hb_can_{a} = yes }}\n\teffect = {{ hb_act_{a} = yes }}\n}}\n"
w("common/scripted_guis/hb_prov_ui.txt",s)
v="# 只供“各省”窗口：刻度换成指针位置，不改任何状态。state scope\n"
for k in("liq","biz","land","mood"): v+=f"hb_ui_pg_{k} = {{\n\tvalue = var:hb_pm_{k}\n\tdivide = 100\n\tmin = 0.05\n\tmax = 0.95\n}}\n"
w("common/script_values/hb_prov_ui.txt",v)

# ---------- 断语 ----------
def cl(name,items,typ="state"):
    o=f"{name} = {{\n\ttype = {typ}\n\trandom_valid = no\n"
    for i,(t,txt) in enumerate(items):
        T[f"{name}_{i}"]=txt; o+="\ttext = {"+(f"\n\t\ttrigger = {{ {t} }}" if t else "")+f"\n\t\tlocalization_key = {name}_{i}\n\t}}\n"
    return o+"}\n"
c="# “各省”窗口的断语，取第一条合用的\n"
q=lambda n,op,x:f"has_variable = {n} var:{n} {op} {x}"
def five(n,a,b,cc,d,e): return [(q(n,"<",20),a),(q(n,"<",40),b),(q(n,"<=",60),cc),(q(n,"<=",80),d),("",e)]
c+=cl("hb_uv_liq",five("hb_pm_liq","#N 钱荒#!","偏紧","平稳","宽松","泛滥"))
c+=cl("hb_uv_biz",five("hb_pm_biz","#N 冷清#!","清淡","平稳","兴旺","火热"))
c+=cl("hb_uv_land",five("hb_pm_land","贱卖","偏低","合理","虚高","#N 虚火#!"))
c+=cl("hb_uv_mood",five("hb_pm_mood","#N 要乱#!","有怨","平静","安乐","归心"))
c+=cl("hb_uv_tag",[(q("hb_pm_run",">",0),"#N 挤兑#!"),(q("hb_p_stage",">=",4),"#N 半割据#!"),(q("hb_p_stage",">=",3),"#N 抗命#!"),("has_variable = hb_p_vac","#v 出缺#!"),(q("hb_pm_sky",">=",1),"遭灾"),(q("hb_p_stage",">=",2),"截留"),(q("hb_p_stage",">=",1),"拖延"),("","")])
CR=[("land","他那一家重农：肯办田庄、水利，不肯办厂"),("arm","他那一家尚武：肯办军械、团练，民生靠后"),("edu","他那一家求变：肯办学堂与新厂，要动庄园"),("rel","他那一家重教：肯办赈济、寺学，产业不动"),("eq","他那一家均平：肯办粮、住与小厂，不容豪产"),("mkt","他那一家放任：肯办工厂、铁路，不肯赈济"),("state","他那一家重官办：样样都想由衙门来办")]
def creed(name,ig):
    it=[]
    for k,t in CR:
        cond=" ".join(f"var:hb_x_{k} >= var:hb_x_{j}" for j,_ in CR if j!=k)
        it.append((f"has_variable = {ig} var:{ig} ?= {{ has_variable = hb_x_land var:hb_x_{k} > 0 {cond} }}",t))
    return cl(name,it+[("","他那一家没什么定见")])
c+=creed("hb_uv_creed","hb_p_ig")+"".join(creed(f"hb_uv_creed_c{i}",f"hb_p_c{i}_ig") for i in(1,2,3))
c+=cl("hb_uv_fac",[(q("hb_p_fac","=",i),T[f"HB_UP_F_{i}"]) for i in range(1,5)]+[("","无党")])
w("common/customizable_localization/hb_prov_ui.txt",c)

# ---------- 文字 ----------
n0=lambda n,o=S,d=0:f"#variable [{V(n,o)}|{d}]#!"
m=lambda n,o=S:f"@money![{V(n,o)}|D]"
T.update(
HB_UP_NAME="各省",HB_UP_TITLE="#BOLD 各省#!",HB_UP_ENTRY_TT="#title 各省#!\\n各省的银根、账本与督抚，和朝廷管各省的章程。",HB_UP_BACK_TT="回到户部",
HB_UP_TAB_LIST="各省",HB_UP_TAB_LIST_TT="逐省查看，单独下令。最要操心的排在最前。",HB_UP_TAB_LAW="章程",HB_UP_TAB_LAW_TT="管所有省的规矩。定好了，平时不必逐省过问。",HB_UP_TAB_FAC="派系",HB_UP_TAB_FAC_TT="督抚之间谁跟谁一伙",
HB_UP_NATION=f"集权度 {n0('hb_center',C)}　截留以上 {n0('hb_p_n2',C)} 省　省债合计 {m('hb_p_debtsum',C)}",
HB_UP_NATION_TT="#title 集权度#!\\n各省向心，按钱粮多少加权。\\n\\n#b 高：#!旨意下得去，国库收得足；各省没钱办事，也不敢报坏消息。\\n#b 低：#!地方有劲头；日子久了，朝廷调不动人，也收不到钱。",
HB_UP_LIST_SUB=f"银根 [{V('hb_pm_liq')}|0]　向心 [{V('hb_p_loy')}|0]",HB_UP_LIST_TT="#title [State.GetNameNoFormatting]#!\\n[State.GetCustom('hb_v_p_say')]",
HB_UP_GOTO="看本省",HB_UP_GOTO_TT="打开原版的省面板",
HB_UP_LIQ_LO="紧",HB_UP_LIQ_HI="松",HB_UP_BIZ_LO="冷",HB_UP_BIZ_HI="热",HB_UP_LAND_LO="贱",HB_UP_LAND_HI="贵",HB_UP_MOOD_LO="怨",HB_UP_MOOD_HI="安",
HB_UP_G_LIQ_TT="#title 银根#!\\n$HB_PM_LIQ_TT$",HB_UP_G_BIZ_TT="#title 市面#!\\n$HB_PM_BIZ_TT$",HB_UP_G_LAND_TT="#title 地价#!\\n$HB_PM_LAND_TT$",HB_UP_G_MOOD_TT="#title 民情#!\\n$HB_PM_MOOD_TT$",
HB_UP_H_GOV="督抚",HB_UP_H_LEDGER="省库本月进出",HB_UP_H_OWN="产业归谁",HB_UP_H_ACT="下令",
HB_UP_GOV_1="#variable [State.GetCustom('hb_v_p_name')]#!　[State.GetCustom('hb_v_p_type')]",
HB_UP_GOV_2=f"[GetPlayer.GetCustom('hb_v_p_sys')] · [{S}.Var('hb_p_ig').GetInterestGroup.GetNameNoFormatting] · [State.GetCustom('hb_uv_fac')]",
HB_UP_TERM=f"任期还剩 {n0('hb_p_term')} 个月",
HB_UP_GOV_TT=f"#title [State.GetCustom('hb_v_p_name')]#!\\n向心 {n0('hb_p_loy')}　实力 {n0('hb_p_pow')}\\n办事 {n0('hb_p_work')}　瞒报 {n0('hb_p_hide')}\\n政令成色 {n0('hb_p_exec')}　胥吏中饱 {n0('hb_p_graft')}\\n本省留成 #variable [{V('hb_p_keep')}|0]%#!　团练 {n0('hb_p_arm')}\\n已在任 {n0('hb_p_ten')} 个月\\n\\n#b 向心：#!$HB_P_LOY_TT$\\n#b 实力：#!$HB_P_POW_TT$\\n#b 成色：#!$HB_P_EXEC_TT$",
HB_UP_DID="督抚在忙什么",HB_UP_DID_TT="督抚每季自己拿一回主意，看性情、手头和他那一家的主张。",
HB_UP_VAC=f"印在，人不在。{n0('hb_p_vac')} 个月内不点，便由吏部掣签。",HB_UP_PICK="点他",HB_UP_SAY_VAC="公文堆在案头，一天比一天高。",
HB_UP_PURSE=f"省库 {m('hb_p_purse')}",HB_UP_PURSE_TT=f"#title 省库#!\\n本省自己的钱，和国库是两本账。\\n省债 {m('hb_p_debt')}，抵 #variable [{SV('hb_p_sv_debtmonths')}|1]#! 个月钱粮。",
HB_UP_IN="进",HB_UP_OUT="出",
HB_UP_L_GOT="分得的税",HB_UP_L_GOT_TT="按留成分到的钱粮，连同私下截留的。出自缴税的人与国库。",HB_UP_L_SOLD="卖官地",HB_UP_L_SOLD_TT="买地的商户付的。地价热时好卖，卖完就没了。",HB_UP_L_GAIN="厂利",HB_UP_L_GAIN_TT="省里官办的厂和省股分到的利润",HB_UP_L_LIJIN="厘金（关卡[State.GetCustom('hb_v_pm_ka')]）",HB_UP_L_LIJIN_TT="货主过卡交的钱。本省与邻省的买卖因此受损。",HB_UP_L_AIDIN="收进协饷",HB_UP_L_AIDIN_TT="别省接济过来的",HB_UP_L_COMP="国库补厘",HB_UP_L_COMP_TT="裁了卡，缺口由国库补上",HB_UP_L_BORROW="向钱庄借",HB_UP_L_BORROW_TT="督抚这个月借进来的，日后连本带利要还",
HB_UP_L_SPEND="衙门开支",HB_UP_L_SPEND_TT="修堤铺路、差役教习，花在本地",HB_UP_L_PAID="还钱庄",HB_UP_L_PAID_TT="省债的本息",HB_UP_L_ACT="督抚自办",HB_UP_L_ACT_TT="他自作主张花的，办厂、募勇、抚恤都在内",HB_UP_L_LOSS="厂子亏空",HB_UP_L_LOSS_TT="官办的厂亏了，由省库贴",HB_UP_L_AIDOUT="拨出协饷",HB_UP_L_AIDOUT_TT="接济别省的",HB_UP_L_RELIEF="赈济",HB_UP_L_RELIEF_TT="买粮熬粥，钱付给卖粮的",HB_UP_L_REMIT="缓征",HB_UP_L_REMIT_TT="灾年少收的钱粮，百姓少交",HB_UP_L_SAVE="救钱庄",HB_UP_L_SAVE_TT="省库垫给钱庄，落到存户手里",
HB_UP_O_SOE="官办",HB_UP_O_SOE_TT="省里出钱盖的厂。利润归省库，亏了也由省库贴。",HB_UP_O_SHR="省股",HB_UP_O_SHR_TT="官督商办的厂里，省里占的股，折成级数。按股分红。",HB_UP_O_WAIT="在盖",HB_UP_O_WAIT_TT="已经动工、还没开张的",HB_UP_O_LIEN="抵给债主",HB_UP_O_LIEN_TT="赖账后被钱庄收走的厂，利润从此归债主",
HB_UP_O_SOE_V=f"[{V('hb_p_soe')}|0] 级",HB_UP_O_SHR_V=f"[{V('hb_p_shr')}|1] 级",HB_UP_O_WAIT_V=f"[{V('hb_p_wait')}|0] 级",HB_UP_O_LIEN_V=f"[{V('hb_p_lien')}|0] 级",
HB_UP_KEEP_NOW=f"[{V('hb_keep',C)}|0]%",HB_UP_LAW_KEEP="地方留成",HB_UP_LAW_GOAL="考成看重什么",HB_UP_LAW_CAP="省债上限",HB_UP_LAW_SYS="督抚怎么来",HB_UP_LAW_WAY="新厂怎么办",HB_UP_LAW_AID="富省接济穷省",HB_UP_LAW_LIJIN="各省设卡抽厘",
HB_UPS_POL_PROV_1="收权",HB_UPS_POL_PROV_2="放权",HB_UPS_POL_PROV_3="看省下菜",HB_UPS_GOAL_OUT="重产出",HB_UPS_GOAL_CALM="重安定",HB_UPS_P_CAP_1="从紧",HB_UPS_P_CAP_2="照旧",HB_UPS_P_CAP_3="从宽",HB_UPS_P_WAY_0="听督抚",HB_UPS_P_WAY_1="官办",HB_UPS_P_WAY_2="官督商办",HB_UPS_P_WAY_3="商办",HB_UPS_PM_AID_POL_0="不派",HB_UPS_PM_AID_POL_1="量力",HB_UPS_PM_AID_POL_2="多派",HB_UPS_PM_LIJIN_BAN="裁撤",HB_UPS_PM_LIJIN_ALLOW="准抽",
HB_UP_NOFAC="督抚之间还没有结成派系",HB_UP_NOFAC_HINT="同一家出身、在任又久的督抚，日后会互相照应，一省出事几省同捂。",
)
w("localization/simp_chinese/hb_prov_ui_l_simp_chinese.yml","l_simp_chinese:\n"+"".join(f' {k}: "{x}"\n' for k,x in T.items()))
