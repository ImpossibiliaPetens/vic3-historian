def w(p,s): open(p,"w",encoding="utf-8-sig",newline="\n").write((tidy(s) if p.endswith(".yml") else s).strip("\n")+"\n")
ST="[SCOPE.sState('hb_p_st').GetName]"
def st(*l): return ["scope:hb_p_st ?= {"]+["\t"+x for x in l]+["}"]
fav=lambda n:f"hb_p_favor = {{ N = {n} }}"
def allfav(n): return ["every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }",f"\t{fav(n)}","}"]
def ch(v,n,lo=None,hi=None): return [f"change_variable = {{ name = {v} add = {n} }}"]+([f"clamp_variable = {{ name = {v} min = {lo} max = {hi} }}"] if hi else [])
loy=lambda n:ch("hb_p_loy",n,0,100); pw=lambda n:ch("hb_p_pow",n,0,100); hid=lambda n:ch("hb_p_hide",n,0,100); arm=lambda n:ch("hb_p_arm",n,0,50)
moral=lambda n:ch("hb_moral",n,0,100)
dirty=["set_variable = { name = hb_p_clk value = 6 }"]
seen=lambda c,extra="":f"scope:hb_p_st ?= {{ {c} }}"+(" "+extra if extra else "")
# 事件：号, 标题, 正文, 臣子的话, 画面, 图标, 选项[(文字, 提示, 条件, ai, 效果, 直接显示的效果)]
EV=[
(1,"解京的银子少了一箱",f"{ST}的钱粮，今年到得比往年迟，数目也不对。督抚说路上打了折。朝廷准他留的，他都留了；没准他留的，他也留了。",
 "“押银的把总说，箱子是在省里封的，封条没动过。臣问那为什么轻了。他说，封的时候就这么轻。”","ip3_official_reading_dictate","event_scales",[
 ("派人去查他的账。","瞒报 −25　恩怨 −10　抄出省库四成归国库","",35,st("hb_do_p_audit = yes")),
 ("下一道严旨，叫他补上。","向心 −4　实力 −3","",30,st(*loy(-4),*pw(-3))),
 ("算了，只当多留他几成。","恩怨 +8　各省恩怨 −1（都看见了）","",20,st(fav(8))+allfav(-1))]),
(2,"调令到了，人没动",f"朝廷的调令到{ST}已经三回。头一回他病了，第二回他母亲病了，第三回，省里的绅商联名说离不开他。",
 "“送旨的差官带回一筐橘子，说督抚大人待人极客气。臣问他几时动身。差官说，橘子很甜。”","votp_hostile_court","event_portrait",[
 ("加他一等官衔，换他进京。","一半的时候他肯走：换人，向心 +15。不肯：恩怨 −10","",40,st("hb_do_p_transfer = yes")),
 ("断了他的饷，看他撑多久。","省库 −60%　实力 −6　恩怨 −15","",25,st("change_variable = { name = hb_p_purse multiply = 0.4 }",*pw(-6),fav(-15))),
 ("他要留，就让他留。","恩怨 +12　各省恩怨 −2","",20,st(fav(12))+allfav(-2))]),
(3,"互保",None,
 "“臣读了三遍，没有一个反字。只是通篇说的都是‘我省’，提到朝廷的地方，用的是‘贵处’。”","votp_conspiring","event_map",[
 ("认了。只求他年年上表。","恩怨 +15　各省恩怨 −3　从此征不动他的兵","",30,st(fav(15))+allfav(-3)),
 ("调兵压境，逼他撤告示。","花国库；向心 +12　实力 −10　当地激进派增加","hb_ev_can_m1p = yes",30,["add_treasury = { value = hb_ev_m1 multiply = -1 }"]+st(*loy(12),*pw(-10),"add_radicals_in_state = { value = 0.06 }")),
 ("请他的老师写信去劝。","向心 +5","",25,st(*loy(5)))]),
(4,"请准自办团练",f"{ST}四处有警，官兵在路上走了一个月还没到。督抚请求就地募勇，饷由本省自筹。",
 "“折子后面附了名册，已经募了三千人。日期写的是上个月。”","ip3_officer_inspecting_peasant_conscripts","event_military",[
 ("准。先把乱子平了。","团练 +12　实力 +6　恩怨 +5　激进派减少","NOT = { AND = { has_variable = hb_pol_prov var:hb_pol_prov = 1 is_ai = yes } }",50,st("hb_do_p_militia = yes")),
 ("不准。等官兵。","恩怨 −8　当地激进派增加","",20,st(fav(-8),"add_radicals_in_state = { value = 0.05 }")),
 ("准一半：人归他带，饷归户部发。","花国库　团练 +6　实力 +2　向心 +4","hb_ev_can_m1p = yes",30,["add_treasury = { value = hb_ev_m1 multiply = -0.5 }"]+st(*arm(6),*pw(2),*loy(4),"add_radicals_in_state = { value = -0.03 }",*dirty))]),
(5,"省里还不起钱了",f"{ST}借钱盖的厂还没出一匹布，利息已经半年没付。放款的钱庄派人坐在藩台衙门里，每天自带午饭。",
 "“臣问藩台，当初拿什么担保的。他说，拿朝廷。臣问朝廷知不知道。他说，现在知道了。”","unspecific_signed_contract","event_scales",[
 ("朝廷替他还。","国库付清省债　侥幸之心 +8　恩怨 +8","scope:hb_p_st ?= { hb_can_p_bailout = yes }",25,st("hb_do_p_bailout = yes")),
 ("不还。谁借给他的，找谁哭去。","省债销去七成，变成坏账　信心受挫　恩怨 −5","",35,st("hb_p_default = yes")),
 ("逼钱庄宽限两年，利息照滚。","省债 +10%　流动性 −4　侥幸之心 +3","",30,st("change_variable = { name = hb_p_debt multiply = 1.1 }")+ch("hb_shock_liq",-4)+moral(3))]),
(6,"乱平了，勇没散",f"{ST}太平已经一年，营盘却比打仗时多了四座。兵勇认得帅旗，不认得龙旗。",
 "“臣问一个小勇，你吃谁的粮。他说吃大帅的。臣说大帅的粮是朝廷发的。他想了想，说那朝廷也该来吃饭。”","unspecific_military_parade","event_military",[
 ("裁。一营一营地裁。","团练 −24　实力 −6　恩怨 −15　散勇滋事","",30,st(*arm(-24),*pw(-6),fav(-15),"add_radicals_in_state = { value = 0.06 strata = lower }",*dirty)),
 ("改编成官军，换旗发饷。","花国库　团练 −12　向心 +6　当地更肯出兵","hb_ev_can_m1p = yes",35,["add_treasury = { value = hb_ev_m1 multiply = -1 }"]+st(*arm(-12),*loy(6),*dirty)),
 ("留着，说不定明年用得上。","恩怨 +5　实力 +4","",20,st(fav(5),*pw(4)))]),
(7,"风调雨顺",f"{ST}报来的奏折说，今年风调雨顺。同一天，邻省报来的奏折说，从{ST}过来的饥民有四万。",
 "“臣把两份折子并排放着。一份纸好，一份字好。后来下雨，臣拿纸好的那份垫了桌脚。”","asia_poor_people_moving","event_skull",[
 ("革了他。饥民由朝廷赈。","花国库　换督抚　瞒报 −20　激进派减少","hb_ev_can_m1p = yes",35,["add_treasury = { value = hb_ev_m1 multiply = -1 }"]+st("hb_p_governor = yes",*hid(-20),"add_radicals_in_state = { value = -0.04 }",fav(-4))),
 ("叫他自己开仓，戴罪办赈。","省库 −50%　瞒报 −10　恩怨 −5","",30,st("change_variable = { name = hb_p_purse multiply = 0.5 }",*hid(-10),fav(-5),"add_radicals_in_state = { value = -0.02 }")),
 ("既然报的是丰年，就按丰年征。","恩怨 −4　瞒报 +10　激进派大增","",10,st(fav(-4),*hid(10),"add_radicals_in_state = { value = 0.08 strata = lower }"))]),
(8,"一省之内，三倍的铁",f"{ST}今年的考成是全国第一，出铁比去年多了三倍。臣派人去称，铁是真的，只是同一堆铁，在三个县各称了一回。",
 "“铁匠说，这堆铁走的路比他都多。”","unspecific_gears_pistons","event_industry",[
 ("降他三级，通报各省。","瞒报 −20　恩怨 −12　各省瞒报 −3","",30,st(*hid(-20),fav(-12))+["every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_hide }"]+["\t"+x for x in hid(-3)]+["}"]),
 ("改考安定，不考产出。","考成改重安定","",25,["set_variable = { name = hb_p_goal value = 2 }"]),
 ("数字好看，就先摆着。","瞒报 +8　侥幸之心 +4　信心 +2","",20,st(*hid(8))+moral(4)+ch("hb_shock_conf",2))]),
(9,"衙门改行卖地",f"{ST}今年的钱粮，三成是卖官地得来的。藩台新刻了一枚印，专门盖地契，已经盖坏了一枚。",
 "“臣问，地卖完了怎么办。藩台说，大人放心，卖得很慢。臣问慢到几时。他说，慢到下一任。”","votp_realist_household","event_map",[
 ("往后卖地的钱，一半解京。","省库 −30% 归国库　恩怨 −8　地价热度 −0.08","",30,["scope:hb_p_st ?= {","\tset_local_variable = { name = hb_v value = { value = var:hb_p_purse multiply = 0.3 max = { value = owner.hb_sv_room min = 0 } } }","\tchange_variable = { name = hb_p_purse subtract = local_var:hb_v }",f"\t{fav(-8)}","\towner = { add_treasury = local_var:hb_v }","}"]+ch("hb_lheat",-.08,.3,4)),
 ("禁。官地一亩不许再卖。","地价热度 −0.2　各省恩怨 −4　信心 −4","",20,allfav(-4)+ch("hb_lheat",-.2,.3,4)+ch("hb_shock_conf",-4)),
 ("由他。省里宽裕，朝廷也省心。","地价热度 +0.08　恩怨 +4　侥幸之心 +4","",30,st(fav(4))+ch("hb_lheat",.08,.3,4)+moral(4))]),
(10,"衙门里只剩一口钟",f"{ST}的堤三年没修，差役半年没领到钱，学堂租给了一家做酱菜的。督抚很听话，每道旨意都回‘遵旨’，然后没有下文。",
 "“臣去的那天正赶上升堂。大堂上只有知县一人。他说别人都回家种地了，请臣替他喊一声威武。”","unspecific_factory_closed","event_fire",[
 ("拨一笔协饷，先把堤修上。","国库拨半年钱粮　恩怨 +10　各省恩怨 −0.5","scope:hb_p_st ?= { hb_can_p_subsidy = yes }",40,st("hb_do_p_subsidy = yes")),
 ("准各省多留五分。","留成 +5%　各省恩怨 +2","hb_can_keep_up = yes",30,["hb_do_keep_up = yes"]),
 ("穷是磨练。叫他们捐俸。","恩怨 −6　瞒报 +10　激进派增加","",15,st(fav(-6),*hid(10),"add_radicals_in_state = { value = 0.04 strata = lower }"))]),
(11,"万民伞",f"{ST}督抚任满，百姓送了一把万民伞，签名写满了还挂出来一截。照例，他该走了。",
 "“臣数了数，有几个名字写得一样。问是谁，说是一个不识字的老头，央了四个人替他写，怕写错。”","asia_farmers_market","event_portrait",[
 ("破例，留他再任。","向心 +6　办事 +12　实力 +5","",40,st(*loy(6),*ch("hb_p_work",12,0,100),*pw(5))),
 ("调他去最难的省。","本省换人；最不听话的一省换成能吏，向心 +15　实力 −4","var:hb_p_n1 > 0",35,st("hb_p_governor = yes",fav(-4))+["ordered_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }","\torder_by = hb_p_sv_danger","\tmax = 1","\tcheck_range_bounds = no","\tset_variable = { name = hb_p_type value = 1 }"]+["\t"+x for x in loy(15)+pw(-4)]+["}"]),
 ("规矩是规矩。","换督抚　各省恩怨 +1","",20,st("hb_p_governor = yes")+allfav(1))]),
(12,"人人都办同一样",f"考成看产出，各省便抢着上工程。{ST}隔壁办了一家，{ST}就办两家。烟囱立起来了，买主还是那几个。",
 "“臣走了三个省，看了五家厂，做的是同一样东西。每一家都说自己是全国第一家。”","unspecific_world_fair","event_industry",[
 ("停批新工程，先看货卖不卖得掉。","考成改重安定　信心 −3　各省恩怨 −3","",30,["set_variable = { name = hb_p_goal value = 2 }"]+ch("hb_shock_conf",-3)+allfav(-3)),
 ("各省报的项目，由户部派定花样。","各省换一样去办　各省恩怨 −1","",35,["set_variable = { name = hb_p_fad value = { integer_range = { min = 1 max = 12 } } }"]+allfav(-1)),
 ("抢着办事总比抢着不办好。","侥幸之心 +5　信心 +2","",20,moral(5)+ch("hb_shock_conf",2))]),
(13,"诏书只贴到城门口","如今各省的税自己收，兵自己养，电报先发给邻省，后发给京城。朝廷的诏书，出了直隶就没人抄了。再这样下去，天下要散。",
 "“有外国公使问臣，办一件事该找谁。臣说找总理衙门。他说找过了，总理衙门叫他去问各省。”","votp_barricade","event_revolutionary_flag",[
 ("权且让步：准各省多留，换他们留在一面旗下。","脆弱的统一 −1　各省恩怨 +8　留成 +5%","",35,["hb_p_take_point = yes","change_variable = { name = hb_keep add = 5 }","clamp_variable = { name = hb_keep min = 5 max = 60 }"]+allfav(8)),
 ("倾国库之力，把离得最近的几省拉回来。","花国库 2%　半割据各省 向心 +15、实力 −8　脆弱的统一不减","hb_ev_can_m3 = yes",35,["add_treasury = { value = hb_ev_m3 multiply = -1 }","every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_stage var:hb_p_stage >= 3 }"]+["\t"+x for x in loy(15)+pw(-8)]+["}"]),
 ("朕就是朝廷，谁敢不从。","脆弱的统一 −1　各省实力 −3　各省恩怨 −6","",20,["hb_p_take_point = yes","every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }"]+["\t"+x for x in pw(-3)+[fav(-6)]]+["}"])]),
(14,"塘报又通了","三年来，没有一省再扣解京的银子。塘报照日子到，调令下去，人也动身。前些年散出去的，一样样收了回来。",
 "“各省的贺折到齐了。臣核了字迹，都是他们自己写的。”","unspecific_ruler_speaking_to_people","waving_flag",[
 ("昭告天下。","脆弱的统一 +1　各省恩怨 +3","",60,["hb_p_give_point = yes"]+allfav(3)),
 ("不声张，趁势再收一收。","脆弱的统一 +1　留成 −5%　各省恩怨 −3","var:hb_keep > 10",20,["hb_p_give_point = yes","hb_do_keep_down = yes"])]),
]
o="""# 央地的事。派发在 common/scripted_effects/hb_prov.txt；单省的事，那一省存作 scope:hb_p_st
# 控制台 event hb_prov.99：在有 hb_debug 时，把全部事件逐日触发一遍
namespace = hb_prov
"""
L=[]
for n,t,d,f,vid,ic,ops in EV:
    k=f"hb_prov.{n}"
    L+=[(k+".t",t),(k+".f",f)]
    if d: L.append((k+".d",d)); desc=f"\tdesc = {k}.d\n"
    else:
        L+=[(k+".d_1",f"仗还在打，{ST}已与各国领事立约：外兵不入境，本省不出兵。告示贴在城门上，落款处没有年号。"),(k+".d_2",f"{ST}自己收税，自己铸钱，自己派人去外国买船。告示上写的是‘保境安民’，保的是本省的境，安的是本省的民。")]
        desc=f"\tdesc = {{\n\t\tfirst_valid = {{\n\t\t\ttriggered_desc = {{\n\t\t\t\tdesc = {k}.d_1\n\t\t\t\ttrigger = {{ is_at_war = yes }}\n\t\t\t}}\n\t\t\ttriggered_desc = {{\n\t\t\t\tdesc = {k}.d_2\n\t\t\t\ttrigger = {{ always = yes }}\n\t\t\t}}\n\t\t}}\n\t}}\n"
    o+=f"\n# {t}\n{k} = {{\n\ttype = country_event\n\tplacement = {'ROOT' if n>12 else 'scope:hb_p_st'}\n\n\ttitle = {k}.t\n{desc}\tflavor = {k}.f\n\n\tduration = 3\n\n\tevent_image = {{\n\t\tvideo = \"{vid}\"\n\t}}\n\ton_created_soundeffect = \"event:/SFX/UI/Alerts/event_appear\"\n\ticon = \"gfx/interface/icons/event_icons/{ic}.dds\"\n\n\timmediate = {{\n\t\tif = {{\n\t\t\tlimit = {{ has_global_variable = hb_debug }}\n\t\t\tdebug_log = \"HBEV|[TimeKeeper.GetCurrentDate.GetString]|{k}\"\n\t\t}}\n\t}}\n"
    for j,(txt,tip,tr,ai,ef) in enumerate(ops):
        a="abcd"[j]; L+=[(f"{k}.{a}",txt),(f"{k}.{a}_tt",tip)]
        o+=f"\n\toption = {{\n\t\tname = {k}.{a}\n"+("\t\tdefault_option = yes\n" if j==(2 if len(ops)>2 else 0) and n not in (4,5) or (n in(4,5) and j==1) else "")+(f"\t\ttrigger = {{\n\t\t\t{tr}\n\t\t}}\n" if tr else "")+f"\t\tai_chance = {{\n\t\t\tbase = {ai}\n\t\t}}\n\t\tcustom_tooltip = {{\n\t\t\ttext = {k}.{a}_tt\n"+"".join(f"\t\t\t{x}\n" for x in ef)+"\t\t}\n\t}\n"
    o+="}\n"
o+="""
# 测试用
hb_prov.99 = {
	type = country_event
	hidden = yes
	orphan = yes
	trigger = { has_global_variable = hb_debug has_variable = hb_p_ready }
	immediate = {
		random_scope_state = {
			limit = { is_incorporated = yes has_variable = hb_p_loy }
			save_scope_as = hb_p_st
			set_variable = { name = hb_p_arm value = 25 }
			change_variable = { name = hb_p_debt add = 200000 }
		}
"""+"".join(f"\t\ttrigger_event = {{ id = hb_prov.{e[0]} days = {i+1} }}\n" for i,e in enumerate(EV))+"\t}\n}\n"
w("events/hb_prov.txt",o)

L+=[l.split("=",1) for l in """hb_p_mod_take=税留在了省里
hb_p_mod_take_desc=百姓的税照交，走到省城就停住了。
hb_p_mod_back=耗羡归公
hb_p_mod_back_desc=从前落在地方手里的一份，如今解到京里。
hb_p_mod_work=衙门的劲头
hb_p_mod_work_desc=省里有钱，就修堤铺路；没钱，就只剩一口钟。
hb_p_mod_defy=号令不行
hb_p_mod_defy_desc=调兵调不动，货过一县缴一道卡。
hb_p_mod_arm=乡勇在册
hb_p_mod_arm_desc=平乱是快，只是吃谁的粮，听谁的话。
hb_p_mod_idle=衙门停摆
hb_p_mod_idle_desc=旧官走了，新官还在路上，账房趁机搬了家。
hb_v_p_none=—
hb_v_p_type_1=能吏
hb_v_p_type_2=贪墨
hb_v_p_type_3=洋务
hb_v_p_type_4=守旧
hb_v_p_type_5=拥兵
hb_v_p_stage_0=听命
hb_v_p_stage_1=拖延
hb_v_p_stage_2=截留
hb_v_p_stage_3=抗命
hb_v_p_stage_4=半割据
hb_v_center_0=各省各过各的，京城只是其中一处。
hb_v_center_1=旨意要靠商量，才下得去。
hb_v_center_2=大事听朝廷的，小事听自己的。
hb_v_center_3=一呼百应。只是应得太齐，像是背过的。
HB_KEEP=地方留成
HB_KEEP_UP=多留五分
HB_KEEP_UP_TT=#title 地方多留五分#!\\n各省有钱办事，一时也高兴。\\n#b 代价：#!国库少收；日子久了，翅膀就硬了。
HB_KEEP_DOWN=少留五分
HB_KEEP_DOWN_TT=#title 地方少留五分#!\\n钱归国库，督抚的本钱慢慢薄下去。\\n#b 代价：#!越有实力的省越恨；穷下来的省，堤没人修，账越报越假。
HB_GOAL_OUT=考成重产出
HB_GOAL_OUT_TT=#title 考成重产出#!\\n各省抢着盖厂修路，肯多借钱。\\n#b 代价：#!都办同一样东西，数字也越报越大。
HB_GOAL_CALM=考成重安定
HB_GOAL_CALM_TT=#title 考成重安定#!\\n少折腾，少借债。\\n#b 代价：#!出了乱子先捂盖子。
HB_DEL_PROV=各省交属官
HB_DEL_PROV_TT=#title 各省交属官#!\\n留成、考成、调任、查账、协饷，由属官按方针办。属官看的是督抚自己报的数，偶尔办反，协饷经手刮一成。裁团练、代偿省债，仍由你定。
HB_POL_PROV_1=收权
HB_POL_PROV_1_TT=#title 收权#!\\n留成往一成五收，稍有拖延就换人。\\n#b 代价：#!各省穷而听话，办不成事，也瞒得更狠。
HB_POL_PROV_2=放权
HB_POL_PROV_2_TT=#title 放权#!\\n留成往四成放，考成重产出，到抗命才换人。\\n#b 代价：#!乱世里各省先自保，后忘了朝廷。
HB_POL_PROV_3=看省下菜
HB_POL_PROV_3_TT=#title 看省下菜#!\\n枝强就收，地方干枯就放，穷省给协饷。\\n#b 代价：#!来回折腾，两头都不十分满意。
HB_DID_PROV_1=属官把地方留成加了五分。
HB_DID_PROV_2=属官把地方留成减了五分。
HB_DID_PROV_3=属官奏请调任了一位督抚。
HB_DID_PROV_4=属官给一省拨了协饷。
HB_DID_PROV_5=属官派人查了一省的账。
HB_P_TRANSFER=调任督抚
HB_P_TRANSFER_TT=#title 调任督抚#!\\n换一位：向心 +15，实力 −5。性情如何，到任才知道。\\n#b 代价：#!衙门停摆半年；抗命以上的省，一半的时候他不走。
HB_P_AUDIT=派员查账
HB_P_AUDIT_TT=#title 派员查账#!\\n瞒报 −30，抄出四成省库归国库。\\n#b 代价：#!督抚记仇，向心慢慢往下掉。
HB_P_SUBSIDY=拨协饷
HB_P_SUBSIDY_TT=#title 拨协饷#!\\n国库拨半年钱粮给省库，督抚感恩。\\n#b 代价：#!花国库；别省看着眼红。
HB_P_MILITIA=准办团练
HB_P_MILITIA_TT=#title 准办团练#!\\n就地募勇，平乱快，肯出兵。\\n#b 代价：#!实力从此抬高一截，不会自己落下来。
HB_P_DISBAND=裁撤团练
HB_P_DISBAND_TT=#title 裁撤团练#!\\n一次裁一批，实力慢慢落。\\n#b 代价：#!散勇滋事，督抚记仇。
HB_P_BAILOUT=代偿省债
HB_P_BAILOUT_TT=#title 代偿省债#!\\n国库替他还清，钱庄保住了。\\n#b 代价：#!花国库；各省都看见了，下回借得更大胆。
HB_P_CENTER=集权度
HB_P_CENTER_TT=各省向心，按钱粮多少加权。
HB_P_LOY=向心
HB_P_LOY_TT=肯不肯听朝廷的。又不肯听、又有本钱，才会抗命；缺一样都不会。
HB_P_POW=实力
HB_P_POW_TT=钱、兵、人手。养起来要好些年，散掉也要好些年。
HB_P_PURSE=省库
HB_P_DEBT=省债
HB_P_HIDE=瞒报
HB_P_WORK=办事
HB_P_ARM=团练
hb_tt_keep_max=留成最多六成
hb_tt_keep_min=留成最少半成
hb_tt_keep_cd=留成半年只动一次
hb_tt_prov_same=眼下就是如此
hb_tt_p_cd_gov=这一省三年内刚换过人
hb_tt_p_cd_audit=两年内刚查过
hb_tt_p_cd_aid=一年内刚拨过
hb_tt_p_cd_arm=一年内刚动过团练
hb_tt_p_defy=半割据之省，派去的人进不了城
hb_tt_p_money=国库拿不出这笔钱
hb_tt_p_calm=地方太平，或朝廷没有战事，不必办团练
hb_tt_p_arm_max=团练已到顶
hb_tt_p_arm_none=这一省没有团练
hb_tt_p_stage3=他已不听调遣，裁不动
hb_tt_p_debt_none=这一省没有欠债""".split("\n")]
w("localization/simp_chinese/hb_prov_l_simp_chinese.yml","l_simp_chinese:\n"+"\n".join(f' {k}: "{v}"' for k,v in L))
