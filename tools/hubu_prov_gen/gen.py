"""生成 mod/hubu_difang 的省级事件与文字：python -X utf8 tools/hubu_prov_gen/gen.py [目标目录]，不给目录就写进 mod/hubu_difang"""
import os,re,sys
S=os.path.dirname(os.path.abspath(__file__))+"/"; sys.path.insert(0,S+".."); from hubu_text import tidy; os.chdir(sys.argv[1] if len(sys.argv)>1 else S+"../../mod/hubu_difang")
src=open(S+"base.py",encoding="utf-8").read()
i=src.index('o="""# 央地的事'); head,tail=src[:i],src[i:]
exec(head)
BAD="选举、世袭之制下撵人，向心不涨，各省恩怨另扣。"
E={e[0]:list(e) for e in EV}
# 花国库的钱，落在当地人手里 → 投资池
def spend(k): return [f"add_treasury = {{ value = {k} multiply = -1 }}",f"add_investment_pool = {k}"]
half=["add_treasury = { value = hb_ev_m1 multiply = -0.5 }","add_investment_pool = { value = hb_ev_m1 multiply = 0.5 }"]
def fix(ef):
    out=[]
    for x in ef:
        m=re.fullmatch(r"add_treasury = \{ value = (hb_ev_m\d) multiply = -(1|0\.5) \}",x)
        out+= [x]+([f"add_investment_pool = {m[1]}" if m[2]=="1" else f"add_investment_pool = {{ value = {m[1]} multiply = 0.5 }}"] if m else [])
    return out
TIP={ # 号.选项: 得 ／ 代价
"1a":"瞒报减三十，四成省库归国库。|督抚记仇（恩怨 −10），往后慢慢离心；同派的省一起捂。","1b":"实力 −3，眼前不动干戈。|向心 −4，钱还是没回来。","1c":"恩怨 +8，他记你的好。|各省恩怨 −1：都看见了，下回都少交。",
"2a":"一半的时候他肯走，换来的人向心 +15。|衙门停摆半年；不肯走，恩怨再 −10。选举、世袭之制下撵人，向心不涨，各省恩怨另扣。","2b":"实力 −6；扣下六成省库归国库（装不下的退回）。|当地的差役、教习先断粮；恩怨 −15。","2c":"恩怨 +12。|各省恩怨 −2：原来调令可以不听。",
"3a":"恩怨 +15，相安无事。|各省恩怨 −3；从此征不动他的兵，税也由他扣。","3b":"向心 +12，实力 −10。|国库出兵费；当地人遭殃，激进派增加。","3c":"向心 +5，一文不花。|他的兵和钱一样没少；别省恩怨 −1.5：看见抗命只换来一封信。",
"4a":"团练 +12，激进派减少，恩怨 +5。|实力 +6，太平以后不会自己落下来。","4b":"实力不涨。|乱子接着乱，当地激进派增加；恩怨 −8。","4c":"团练 +6，向心 +4。|饷由国库出；实力仍要 +2。",
"5a":"钱庄收回本钱，恩怨至多 +8，欠得多才加得多。|国库付清全部省债；侥幸之心 +8，下回各省借得更大胆。","5b":"国库一文不出。|七成变成坏账，存钱的人与钱庄认亏，信心受挫；债主先收省里的厂。","5c":"眼下谁也不倒。|省债 +10%，市面银根 −4，侥幸之心 +3。",
"6a":"团练 −24，实力 −6。|散勇没饭吃，当地激进派增加；恩怨 −15。","6b":"团练 −12，向心 +6。|国库付一笔改编的饷。","6c":"恩怨 +5。|实力 +4：兵留着，将来听谁的不好说。",
"7a":"瞒报 −20，饥民有粥喝，激进派减少。|国库出赈银；衙门停摆半年，旧官那一家记恨。选举之制下撵人，激进派又添一层。","7b":"瞒报 −10，激进派略减。|省库去一半，买粮雇人都花在当地；往后半年衙门没钱办事，恩怨 −5。","7c":"税照数收上来。|灾民变流民，激进派大增；瞒报 +10，下回他还这么报。",
"8a":"瞒报 −20，各省瞒报 −3。|恩怨 −12；他在省里的人都跟着停手，本省办事 −6。","8b":"数字不再越报越大。|考成改重安定，各省少办厂，出了乱子先捂盖子。","8c":"信心 +2。|瞒报 +8，侥幸之心 +4：你看见的账更假了。",
"9a":"三成省库归国库。|恩怨 −8，地价热度 −0.08，持地的人先亏。","9b":"地价热度 −0.2，虚火退下去。|各省恩怨 −4，信心 −4；拿地作押的钱庄难受。","9c":"恩怨 +4，衙门有钱。|地价热度 +0.08，侥幸之心 +4：地卖完那天，亏空一起来。",
"10a":"省库得半年钱粮，恩怨 +10。|钱出自国库；别省恩怨 −0.5。","10b":"留成 +5%，各省恩怨 +2。|国库从此少收半成；强省也一样多留，翅膀更硬。","10c":"国库一文不出。|恩怨 −6，瞒报 +10；差役改向百姓伸手，激进派增加。",
"11a":"向心 +6，办事 +12。|实力 +5：好官坐久了，也是坐大。","11b":"最不听话的一省由他去接，向心 +15，实力 −4。|本省换个生人，恩怨 −4，激进派略增；那一省旧官的门路记恨，衙门停摆半年。选举、世袭之制下撵人，向心不涨，各省恩怨另扣。","11c":"各省恩怨 +1：规矩一样。|能吏走了，来的是谁看运气；当地激进派略增。",
"12a":"不再一窝蜂。|考成改重安定，办厂的停了手；信心 −3，各省恩怨 −3。","12b":"两年里各省各办一样，不再撞在一起。|不看本地长处与督抚的本事，办起来别扭：各省办事 −4，恩怨 −1。","12c":"信心 +2，工程照开。|侥幸之心 +5；货卖不掉时，厂主与钱庄一起吃亏。",
"13a":"各省恩怨 +8，先稳住。|脆弱的统一 −1；留成 +5%，国库少收。","13b":"半割据各省向心 +15，实力 −8，脆弱的统一不减。|国库出一大笔军费与犒赏。","13c":"各省实力 −3。|脆弱的统一 −1；各省恩怨 −6。",
"14a":"脆弱的统一 +1，各省恩怨 +3。|排场的钱由国库出，花在沿途。","14b":"脆弱的统一 +1，留成 −5%，国库多收。|各省恩怨 −3，强省恨得更多。","14c":"脆弱的统一 +1，不花钱，也不得罪人。|各省松了口气：瞒报 +4，解京的账又开始打折。"}
E[11][6][1]=E[11][6][1][:4]+(E[11][6][1][4]+st("add_radicals_in_state = { value = 0.02 }"),)
E[11][6][2]=E[11][6][2][:4]+(E[11][6][2][4]+st("add_radicals_in_state = { value = 0.01 }"),)
E[12][6][1]=E[12][6][1][:4]+(["set_variable = { name = hb_p_spread value = 1 months = 24 }","every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }",f"\t{fav(-1)}"]+["\t"+x for x in ch("hb_p_work",-4,0,100)]+["}"],)
E[14][6][0]=E[14][6][0][:4]+(["add_treasury = { value = hb_ev_m1 multiply = -1 }"]+E[14][6][0][4],)
E[14][6][0]=E[14][6][0][:2]+("hb_ev_can_m1p = yes",)+E[14][6][0][3:]
def sub(n,j,ef,tr=None,ai=None):
    o=list(E[n][6][j]); o[4]=ef
    if tr is not None: o[2]=tr
    if ai is not None: o[3]=ai
    E[n][6][j]=tuple(o)
cut=lambda k:["\tset_local_variable = { name = hb_v value = { value = var:hb_p_purse multiply = "+k+" max = { value = owner.hb_sv_room min = 0 } } }","\tchange_variable = { name = hb_p_purse subtract = local_var:hb_v }"]
sub(2,1,["scope:hb_p_st ?= {"]+cut("0.6")+["\t"+x for x in pw(-6)+[fav(-15)]]+["\towner = { add_treasury = local_var:hb_v }","}"])
sub(3,2,allfav(-1.5)+st(*loy(5),fav(1.5)))
sub(7,0,E[7][6][0][4][:1]+st("owner = { save_temporary_scope_as = hb_pc }","hb_p_ousted = yes","hb_p_governor = yes","hb_p_halt = yes",*hid(-20),"add_radicals_in_state = { value = -0.04 }",fav(-4)))
sub(7,1,st("set_local_variable = { name = hb_v value = { value = var:hb_p_purse multiply = 0.5 } }","change_variable = { name = hb_p_purse subtract = local_var:hb_v }",*hid(-10),fav(-5),"add_radicals_in_state = { value = -0.02 }")+["add_investment_pool = local_var:hb_v"],"scope:hb_p_st ?= { var:hb_p_purse >= { value = var:hb_p_tax multiply = 2 } }")
sub(8,0,E[8][6][0][4]+st(*ch("hb_p_work",-6,0,100)))
sub(11,1,st("hb_p_swap = yes",fav(-4),"add_radicals_in_state = { value = 0.02 }"),"scope:hb_p_st ?= { has_variable = hb_p_ig } any_scope_state = { is_incorporated = yes has_variable = hb_p_ig NOT = { this = scope:hb_p_st } }")
E[14][6].append(("知道了。","","",30,["hb_p_give_point = yes"]+["every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }"]+["\t"+x for x in hid(4)]+["}"]))
allv=lambda *l:["every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_loy }"]+["\t"+x for x in l]+["}"]
loan=["set_local_variable = { name = hb_v value = hb_p_sv_floan }"]
E[15]=[15,"洋行认得藩台的印",f"{ST}瞒着京里，拿自家的厘金作押，向洋行借了一笔。合同是洋文的，藩台只认得自己那枚印。",
 "“臣请人把合同译出来。译的人翻到最后一页，抬头看了臣一眼，说上面写着：如本省不还，向其君主索取。”","unspecific_signed_contract","event_scales",[
 ("认下这笔账，从此归国债。","省库得这笔洋银，恩怨 +12。|本金记进国家外债，利息由国库年年付给外国；实力 +4。","has_variable = hb_lender scope:hb_p_st ?= { hb_p_sv_floan >= var:hb_p_tax }",30,
   ["scope:hb_p_st ?= {","\tset_local_variable = { name = hb_v value = hb_p_sv_floan }","\tchange_variable = { name = hb_p_purse add = { value = local_var:hb_v divide = owner.hb_sv_fxrate } }",f"\t{fav(12)}"]+["\t"+x for x in pw(4)]+["}","change_variable = { name = hb_fdebt add = local_var:hb_v }","if = {","\tlimit = { NOT = { has_variable = hb_creditor } }","\tset_variable = { name = hb_creditor value = var:hb_lender }","}","var:hb_lender ?= { add_investment_pool = { value = local_var:hb_v multiply = -1 } }"]),
 ("行文各国：地方借款，朝廷概不承认。","不添国债，省里也没拿到银子。|国家信用 −5，洋行往后要价更高；恩怨 −12。","",35,ch("hb_cred",-5,0,100)+st(fav(-12))),
 ("押下合同，叫本省钱庄凑这笔钱。","银子留在国内，利息也留在国内。|钱庄银根 −3；省债添半年钱粮，将来还不还得上看他。","investment_pool >= scope:hb_p_st.hb_p_sv_halfyear2",25,
   st("set_local_variable = { name = hb_v value = { value = var:hb_p_tax multiply = 6 } }","change_variable = { name = hb_p_purse add = local_var:hb_v }","change_variable = { name = hb_p_debt add = local_var:hb_v }")+["add_investment_pool = { value = local_var:hb_v multiply = -1 }"]+ch("hb_shock_liq",-3))]]
E[16]=[16,"换了规矩","官制改了。新章程一共四十二条，抄送各省，限一月张挂。旧官看见的是自己还能坐几天，新人看见的是几时轮到自己。",
 "“臣去吏部，见书办把旧册子一本本搬下楼。臣问搬去哪里。他说先放着，上回改章程，后来又搬回来了。”","ip3_official_reading_dictate","event_scales",[
 ("限期照办，谁拖参谁。","各省一年内换齐。|三年里人生地疏，办事打折；各省恩怨 −3。","",30,["every_scope_state = {","\tlimit = { is_incorporated = yes has_variable = hb_p_term var:hb_p_term > 12 }","\tset_variable = { name = hb_p_term value = { integer_range = { min = 1 max = 12 } } }","}"]+allv(fav(-3))),
 ("旧官给半年恩俸，体面地走。","各省恩怨 +3。|恩俸由国库出，进了旧官的腰包；三年里办事照样打折。","hb_ev_can_m1p = yes",35,spend("hb_ev_m1")+allv(fav(3))),
 ("慢慢来，任满再说。","一时没有波澜。|旧人占着位子，新章程落不了地：过渡再长两年，这几年办事都打折。","",25,["set_variable = { name = hb_p_shift value = 1 months = 60 }"])]]
E[17]=[17,"选出来的不是自己人",f"{ST}票数数了三遍，胜的那位在台上讲了一个时辰，提到朝廷两回，两回都是‘他们’。",
 "“臣问一位投票的老者为什么选他。老者说，这人不认识京里的人。臣说臣就是京里的人。老者说，看得出来。”","unspecific_ruler_speaking_to_people","event_portrait",[
 ("既选了，就认。","恩怨 +6，当地激进派减少。|他先替本地说话，后替朝廷办事：实力 +3，往后政令在这里都要打折。","",40,st(fav(6),*pw(3),"add_radicals_in_state = { value = -0.02 }")),
 ("协饷先停一停，看他怎么讲。","实力 −3；扣下四成省库归国库（装不下的退回）。|先苦的是学堂和堤工；恩怨 −10。","",20,["scope:hb_p_st ?= {"]+cut("0.4")+["\t"+x for x in pw(-3)+[fav(-10)]]+["\towner = { add_treasury = local_var:hb_v }","}"]),
 ("请他进京，商量他要什么。","向心 +8。|他要的是钱：国库拨给本省半年钱粮；别省恩怨 −1，都想进京。","scope:hb_p_st ?= { owner = { hb_sv_purse >= prev.hb_p_sv_aid } }",30,
   st("set_local_variable = { name = hb_v value = hb_p_sv_aid }","change_variable = { name = hb_p_purse add = local_var:hb_v }",*loy(8))+["add_treasury = { value = local_var:hb_v multiply = -1 }"]+allfav(-1))]]
E[18]=[18,"都是某公的门生",f"{ST}督抚过寿，来了九位道台、四位藩台，进门先磕头叫老师。席面摆到街上，衙门歇了三天。",
 "“臣也收到了帖子，去看了看。礼单上有一省的名字，臣以为是人名。后来知道，就是一省。”","votp_conspiring","event_portrait",[
 ("能办事就好，由他们去。","门下各省办事 +3，互相帮衬。|从此多了一派：互相包庇，瞒报更重；动一个，得罪一串。","",35,st(fav(5))),
 ("把他升到京里来，看着他。","这一派没了头领，多半就此散了。|本省换生人，衙门停摆；各省恩怨 −2，都知道不能做得太好。选举、世袭之制下撵人，向心不涨，各省恩怨另扣。","scope:hb_p_st ?= { hb_can_p_transfer = yes }",30,st("hb_do_p_transfer = yes")+allfav(-2)),
 ("扶他的对头，叫他们互相看着。","全国督抚瞒报 −6：都在写信告发别人。|各省办事 −5，折子里一半是骂人的；恩怨 −8。","",25,st(fav(-8))+allv(*hid(-6),*ch("hb_p_work",-5,0,100)))]]
E[19]=[19,"两派的折子",f"为{ST}该不该修一条路，一派递了三十一道折子说该修，另一派递了三十道，说该修，但不能由他们修。",
 "“臣把六十一道折子称了，左边重些。皇上问臣意思。臣说左边那边的砚台好。”","votp_hostile_court","event_scales",[
 ("两边都申饬，各打五十。","向心都 +2，这一阵消停了。|两边都记恨：各省恩怨 −3；路没有修。","",35,allv(*loy(2),fav(-3))),
 ("听人多的那边。","这一省恩怨 +10，路修起来，办事 +8。|得势的更得势：实力 +5；别省恩怨 −3。","",25,allfav(-3)+st(fav(13),*pw(5),*ch("hb_p_work",8,0,100))),
 ("叫两边各出一半银子，合修。","各省向心 +1，路也有了，本省办事 +3。|这一省省库少三成；修到一半多半要为谁题匾再吵，瞒报 +5。","",30,allv(*loy(1))+["scope:hb_p_st ?= {","\tset_local_variable = { name = hb_v value = { value = var:hb_p_purse multiply = 0.3 } }","\tchange_variable = { name = hb_p_purse subtract = local_var:hb_v }"]+["\t"+x for x in hid(5)+ch("hb_p_work",3,0,100)]+["}","add_investment_pool = local_var:hb_v"])]]
E[20]=[20,"一斗米，缴到仓里剩六升",f"{ST}的农户缴粮，先过大斗，再过筛子，地上洒的归扫地的。扫地的是书办的舅子，在城里有三进院子。",
 "“臣看见他把斗踢了一脚，米就沉下去一寸。他说这叫手艺，祖上传了三代。”","asia_farmers_market","event_scales",[
 ("革了这批书办，换一套斗。","中饱 −18，百姓少缴冤枉粮。|半年里没人认得鱼鳞册，本省税收少一成二；恩怨 −5。","scope:hb_p_st ?= { hb_can_p_clean = yes }",35,st("hb_do_p_clean = yes")),
 ("给他们发足工食，断了借口。","中饱 −10，办事 +6。|工食银由国库先垫；过几年不发，手又伸回来。","hb_ev_can_m1p = yes",30,spend("hb_ev_m1")+st("change_variable = { name = hb_p_graft subtract = 10 }","clamp_variable = { name = hb_p_graft min = 0 max = 60 }",*ch("hb_p_work",6,0,100))),
 ("自古如此。","谁也不得罪。|农户接着多缴：中饱 +6，当地激进派增加。","",15,st("change_variable = { name = hb_p_graft add = 6 }","clamp_variable = { name = hb_p_graft min = 0 max = 60 }","add_radicals_in_state = { value = 0.04 strata = lower }"))]]
EV=[]
for n in sorted(E):
    e=E[n]; ops=[]
    for j,(txt,tip,tr,ai,ef) in enumerate(e[6]):
        a,b=(TIP[f"{n}{'abc'[j]}"] if n<15 else tip).split("|"); ops.append((txt,f"{a}\\n代价：{b}",tr,ai,fix(ef) if n<15 else ef))
    EV.append((*e[:6],ops))
tail=tail.replace("'ROOT' if n>12 else","'ROOT' if n in (13,14,16) else")
# 新文字
add=open(S+"names.txt",encoding="utf-8").read()+"""
hb_v_p_name_0=本省督抚
hb_v_p_name_c=人选
hb_v_p_pro_1=能吏：账清、事办得成；坐久了百姓只认他
hb_v_p_pro_2=贪墨：听话时最听话；省库漏，账也假
hb_v_p_pro_3=洋务：肯办厂；肯借债，也不大听招呼
hb_v_p_pro_4=守旧：最顺从；什么也不办
hb_v_p_pro_5=拥兵：平乱快；兵只认他
hb_v_p_did_0=这一季没什么主意
hb_v_p_did_1=办了一处厂
hb_v_p_did_2=借钱发饷
hb_v_p_did_3=设卡抽厘
hb_v_p_did_4=私下募勇
hb_v_p_did_5=开仓抚恤
hb_v_p_did_6=把坏消息压在抽屉里
hb_v_p_did_7=写信向邻省借粮饷
hb_v_p_did_8=想办厂，没凑齐钱
hb_v_p_sys_1=朝廷任命
hb_v_p_sys_2=本省选举
hb_v_p_sys_3=军人治省
hb_v_p_sys_4=世家承袭
hb_v_p_sys_5=公社推举
hb_v_p_sys_6=领地议会
hb_v_p_way_0=听督抚
hb_v_p_way_1=官办
hb_v_p_way_2=官督商办
hb_v_p_way_3=商办
hb_v_p_fac_0=无党
hb_v_p_fac_x=无主
hb_v_p_fac_1=[SCOPE.GetRootScope.GetState.GetOwner.MakeScope.Var('hb_f_1_home').GetState.GetName]派
hb_v_p_fac_2=[SCOPE.GetRootScope.GetState.GetOwner.MakeScope.Var('hb_f_2_home').GetState.GetName]派
hb_v_p_fac_3=[SCOPE.GetRootScope.GetState.GetOwner.MakeScope.Var('hb_f_3_home').GetState.GetName]派
hb_v_p_fac_4=[SCOPE.GetRootScope.GetState.GetOwner.MakeScope.Var('hb_f_4_home').GetState.GetName]派
hb_v_p_say_vac=印在，人不在。等着点新督抚。
hb_v_p_say_4=告示上已经不写年号了。
hb_v_p_say_3=调令下去，没有回音。
hb_v_p_say_2=解京的银子，路上总要少一些。
hb_v_p_say_1=旨意都接，办得慢。
hb_v_p_say_debt=债主坐在藩台衙门里。
hb_v_p_say_sky=粥厂前的队，天没亮就排起来了。
hb_v_p_say_run=钱铺门口挤满了人，都要现银。
hb_v_p_say_graft=百姓缴一斗，仓里收六升。
hb_v_p_say_poor=衙门穷得只剩规矩。
hb_v_p_say_apart=督抚那一家不在朝，话说不到一处。
hb_v_p_say_alien=督抚是外来人，本地绅商不买账。
hb_v_p_say_0=太平无事，至少折子上是。
hb_p_mod_levy=耗羡与陋规
hb_p_mod_levy_desc=正税之外，还有一层。落在缴粮的人头上。
hb_p_mod_clean=书办换了一茬
hb_p_mod_clean_desc=新人还没认全鱼鳞册，头半年收不齐税。
hb_p_mod_ig_yes=点了我家的人
hb_p_mod_ig_yes_desc=有人放了督抚，祠堂里放了一挂鞭。
hb_p_mod_ig_no=撵了我家的人
hb_p_mod_ig_no_desc=任期没满就叫人卷铺盖，这一家要记一年。
hb_p_mod_ig_pass=名单上有，圣旨上没有
hb_p_mod_ig_pass_desc=候选摆了出来，点的是别家。
hb_p_mod_veto=票是白投的
hb_p_mod_veto_desc=选出来的人，朝廷不认。
HB_P_SEIZE=厂子收归部办
HB_P_SEIZE_TT=#title 收归部办#!\\n省里官办的厂改归户部，利润不再拨给省里。\\n#b 代价：#!恩怨 −25，向心 −8；这一省五年里不肯再办厂，办厂欠的债仍是他的。
HB_P_CLEAN=整顿胥吏
HB_P_CLEAN_TT=#title 整顿胥吏#!\\n中饱 −18，百姓少缴冤枉粮。\\n#b 代价：#!半年里没人替你收税，本省税收漏掉一成二；督抚恩怨 −5。留成低、官俸薄，过几年手又伸回来。
HB_P_AUTO=自动任命
HB_P_AUTO_TT=#title 自动任命#!\\n开着，出缺由吏部从执政各家里按分量抽人；关了，每省摆三名候选等你点。\\n#b 代价：#!开着，谁势大就用谁的人，势大的更势大；关了，半年不点，公事便积压。
HB_P_AVOID=回避本籍
HB_P_AVOID_TT=#title 回避本籍#!\\n官员不得在本省做官：向心 +3，也难结派。\\n#b 代价：#!人地两生，各省办事 −5。两年内不能改回。
HB_P_VETO=驳回重选
HB_P_VETO_TT=#title 驳回重选#!\\n刚选出来三个月以内，叫本省再选一次。\\n#b 代价：#!两年里正统性 −6；当地激进派增加，恩怨 −10；再选未必合你的意。
HB_P_DIET=请议会点头
HB_P_DIET_TT=#title 请议会点头#!\\n一年之内，留成可以增减。\\n#b 代价：#!国库拨给各省一个月钱粮，强省拿得最多。
HB_P_PICK_1=点第一位
HB_P_PICK_2=点第二位
HB_P_PICK_3=点第三位
HB_P_PICK_1_TT=[THIS.GetState.GetCustom('hb_v_p_c1_name')]　[THIS.GetState.GetCustom('hb_v_p_c1_type')]\\n出自：[THIS.GetState.MakeScope.Var('hb_p_c1_ig').GetInterestGroup.GetName]（执政的一家）\\n#b 代价：#!用自己人，那一家更得势；没点到的不高兴；他那一家信什么，这一省往后就办什么。
HB_P_PICK_2_TT=[THIS.GetState.GetCustom('hb_v_p_c2_name')]　[THIS.GetState.GetCustom('hb_v_p_c2_type')]\\n出自：[THIS.GetState.MakeScope.Var('hb_p_c2_ig').GetInterestGroup.GetName]（执政的一家）\\n#b 代价：#!用自己人，那一家更得势；没点到的不高兴；他那一家信什么，这一省往后就办什么。
HB_P_PICK_3_TT=[THIS.GetState.GetCustom('hb_v_p_c3_name')]　[THIS.GetState.GetCustom('hb_v_p_c3_type')]\\n出自：[THIS.GetState.MakeScope.Var('hb_p_c3_ig').GetInterestGroup.GetName]（当地有势、不在朝的一家）\\n#b 代价：#!当地人服他，他却不看朝廷脸色：向心 −6。
HB_P_WAY_0=办厂听督抚
HB_P_WAY_0_TT=#title 新厂听督抚的#!\\n他信什么，就怎么办。\\n#b 代价：#!各省各样；好大喜功的都办成官办，亏了是省里的。
HB_P_WAY_1=一律官办
HB_P_WAY_1_TT=#title 一律官办#!\\n厂归省里，厂利进省库，地方有钱办事。\\n#b 代价：#!七成靠借，亏了省库年年贴一半，债照还；省里有了自己的财源，就没那么听话。
HB_P_WAY_2=官督商办
HB_P_WAY_2_TT=#title 一律官督商办#!\\n省里出三成，商人出七成，省里按股分红。\\n#b 代价：#!官插手多了，商人不敢再来；分到的也少。
HB_P_WAY_3=一律商办
HB_P_WAY_3_TT=#title 一律商办#!\\n商人自己出钱，赚了赔了都是他的；市面好时办得最多。\\n#b 代价：#!省库没有厂利；一半本钱是借来炒的，投机随之上涨；一打仗、一乱、信心一差，商人便收手。
HB_P_CAP_1=省债从紧
HB_P_CAP_1_TT=#title 省债上限减半#!\\n赖账少，钱庄安稳。\\n#b 代价：#!穷省借不到钱，厂办不起来，饷也发不出。
HB_P_CAP_2=省债照旧
HB_P_CAP_2_TT=#title 省债上限照旧#!\\n大约九个月到两年钱粮。\\n#b 代价：#!每隔些年总有一两省还不上，存钱的人认亏。
HB_P_CAP_3=省债从宽
HB_P_CAP_3_TT=#title 省债上限加六成#!\\n工程多，市面热。\\n#b 代价：#!还不上时亏空也大六成，变成钱庄的坏账。
HB_F_USE=重用此派
HB_F_USE_TT=#title 重用此派#!\\n三年里多用他们的人；门下各省恩怨 +8。\\n#b 代价：#!别省恩怨 −4；这一派占的省越来越多，瞒报也跟着重。
HB_F_SPLIT=分化此派
HB_F_SPLIT_TT=#title 分化此派#!\\n许头领以外最强的一人自立门户：离派，恩怨至多 +18，看给了他多少。\\n#b 代价：#!国库拨他半年钱粮，不够就尽库里的给；这一派其余各省恩怨 −6，瞒报 +4。
HB_P_GRAFT=胥吏中饱
HB_P_GRAFT_TT=百姓缴的，与仓里收的，差多少。留成低、官俸薄、长官贪，手就伸得长。
HB_P_EXEC=政令成色
HB_P_EXEC_TT=一道旨意到这一省，能当几成用。看听不听话，也看办不办得成。
hb_tt_p_dietno=领地议会不点头，留成动不得
hb_tt_p_dietok=议会刚点过头，趁早用
hb_tt_p_soe_none=这一省没有官办的厂
hb_tt_p_cd_clean=三年内刚整顿过
hb_tt_p_graft_low=胥吏还算规矩
hb_tt_p_vac=眼下没有出缺
hb_tt_p_veto_auto=只有选举官僚而朝廷专断的国家，才驳得回
hb_tt_p_veto_new=选出来超过三个月，驳不动了
hb_tt_p_cd_veto=一年内刚驳回过一次
hb_tt_p_sys1=只有任命官僚时才有的点
hb_tt_p_sys13=督抚由朝廷派时才管得着
hb_tt_p_sys6=没有领地议会
hb_tt_p_cd_avoid=两年内刚改过
hb_tt_p_way_law=放任经济之下，不许新设官办
hb_tt_p_way_cmd=指令经济之下，办厂归朝廷
hb_tt_f_none=没有这一派
hb_tt_f_used=正用着他们
hb_tt_f_two=这一派只有一省，无从分化
hb_tt_p_debt_small=欠债还不到一个月钱粮，用不着朝廷
hb_tt_p_cd_bail=一年内刚代偿过
hb_tt_f_cd=一年内刚分化过一派"""
a='下回借得更大胆。\nHB_P_CENTER='
assert "hb_tt_p_debt_none=这一省没有欠债" in tail
tail=tail.replace("hb_tt_p_debt_none=这一省没有欠债","hb_tt_p_debt_none=这一省没有欠债\n"+add.replace("\\","\\\\"))
# 旧按钮说明补代价
tail=tail.replace("由属官按方针办。属官看的是","由属官按方针办。\\\\n#b 代价：#!属官看的是")
tail=tail.replace("一半的时候他不走。\nHB_P_AUDIT=","一半的时候他不走。"+BAD+"\nHB_P_AUDIT=").replace("国库替他还清，钱庄保住了。","国库替他还清，钱庄保住了；欠得多，他感激得多。").replace("hb_tt_p_debt_none=这一省没有欠债\n","")
tail=tail.replace("\timmediate = {\n\t\trandom_scope_state","\timmediate = {\n\t\tset_variable = { name = hb_p_asplayer value = 1 }\t# 叫观战的朝廷也走玩家那一路（候选名单）\n\t\trandom_scope_state")
exec(tail)
