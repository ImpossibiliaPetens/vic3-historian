"""央地模块的 Python 双胞胎：prov() 与 mod/hubu_difang/common/scripted_effects/hb_prov_model.txt 是同一套方程。

用法：python -X utf8 tools/hubu_prov_sim.py [--seeds 30] [--policy 高留成 ...] [--env 太平 ...] [--trace 种子]
      --gen    把 prov() 逐句译成脚本（借 hubu_gen.py 的译法）；改了 prov() 就重跑
      --check debug.log   拿实机 PX/PY 行逐省逐月核对
"""
import argparse, ast, math, random, re, statistics as st
from pathlib import Path


def cl(x, a, b): return a if x < a else b if x > b else x


# 当地六类人（实机里是引擎的八个利益集团，主张逐条读法律态度，不按名字写死；这里只取大样）
IG = ["地主", "教士", "军方", "士人", "实业", "农工"]; SH = [.42, .17, .08, .08, .08, .17]
AX = [dict(land=2), dict(rel=2, land=1), dict(arm=2), dict(edu=2, mkt=1), dict(mkt=2), dict(eq=2)]
# 各家出身的人是什么性情：能吏 贪墨 洋务 守旧 拥兵
TY = [[10, 30, 3, 52, 5], [22, 15, 3, 58, 2], [8, 15, 12, 10, 55], [50, 10, 30, 8, 2], [18, 27, 52, 2, 1], [48, 22, 5, 22, 3]]
CAT = ["田庄", "工厂", "军工", "学堂", "民生"]
GAIN = [0, 4, 2, 3, 5]  # 投了这一类，哪一家更得势


class P:
    """一省。p_xxx 对应 state 上的 hb_p_xxx；钱的单位是镑"""
    def __init__(s, tax=25000):
        s.p_tax = tax                                       # 本省一个月的钱粮
        s.p_loy, s.p_pow, s.p_hide, s.p_work = 58, 26, 25, 50  # 向心 实力 瞒报 办事
        s.p_purse, s.p_debt, s.p_miss = tax * 2, 0, 0
        s.p_type, s.p_stage, s.p_age = 1, 0, 0
        s.cats = [0] * 5; s.p_soe, s.p_shr, s.p_gain = 0, 0, 0                # 官办几级；官督商办里省占的股（折成级）；本月分到的利润（可为负）
        s.p_out, s.p_graft, s.p_exec, s.p_keep = 0, 18, 55, 25  # 本月衙门花掉的；胥吏中饱 0–60；政令成色 0–100；这一省眼下实行的留成
        s.p_ext, s.p_got, s.p_sold, s.p_paid = 0, 0, 0, 0   # 厘金、省际协饷等外来进出（用过清零）；本月分得的税；卖地；还给钱庄的
        s.p_arm, s.p_fav = 0, 0                             # 团练 0–50；恩怨 −40～40，自己会淡
        s.slot = 0; s.ten = 0; s.fac = 0; s.cd = 0; s.ig, s.term, s.sh = 0, 60, list(SH)  # 督抚属哪一家、还剩几月、当地各家占比（实机读引擎）
        s.p_tur, s.p_pool, s.p_boom = 0, 0, 0               # 动乱 0–1（实机读原版）；本月与钱庄的往来；1 = 本月还不起债


def prov(s, q_kset, q_w, q_buy, q_rate, q_goal, q_stat, q_n4, q_ol, q_ow, q_oh, q_op, q_tk):
    """一省一月。只许用：赋值、加减乘除、cl/max/min、if/elif、比较与 and/or（hubu_gen.py 要逐句译）。"""
    # q_kset：朝廷定的留成；q_ol q_ow q_oh q_op：官制与各项国法给向心、办事、瞒报、实力的加减；q_tk：私截好不好截（地税 1，所得税最难）
    # 督抚性情：1 能吏 2 贪墨 3 洋务 4 守旧 5 拥兵
    q_tl = 0
    q_th = 0
    q_tp = 0
    q_leak = .015
    if s.p_type == 1:
        q_tl = 5
        q_th = -10
    elif s.p_type == 2:
        q_tl = -3
        q_th = 25
        q_leak = .04
    elif s.p_type == 3:
        q_tl = -2
        q_tp = 4
    elif s.p_type == 4:
        q_tl = 7
        q_th = 5
    elif s.p_type == 5:
        q_tl = -10
        q_tp = 12

    # 成色：听话、能办事，令才走样得少。留成的新章程照成色慢慢落地，不是一道旨意就变
    q_t = .6 * s.p_loy + .4 * s.p_work - .2 * s.p_graft + 4
    s.p_exec = cl(q_t, 5, 100)
    s.p_keep = s.p_keep + (q_kset - s.p_keep) * (.02 + .0016 * s.p_exec)
    q_keep = s.p_keep

    # 留在省里几成：朝廷准留的，加上私下扣的
    q_take = q_keep
    if s.p_stage == 2: q_take = q_keep + 8 * q_tk
    if s.p_stage == 3: q_take = q_keep + 20 * q_tk
    if s.p_stage == 4: q_take = q_keep + 40 * q_tk
    q_take = min(q_take, 90)
    # 地价热时卖官地，买地的是投资池里的闲钱（q_buy：每月卖出相当于几成钱粮）
    q_sell = s.p_tax * q_buy
    # 省办的厂分了红就进省库；亏了省库贴，贴到见底为止
    s.p_got = s.p_tax * q_take / 100
    s.p_sold = q_sell
    q_have = max(s.p_purse + s.p_got + q_sell + s.p_gain + s.p_ext, 0)
    s.p_ext = 0

    # 花销：架子搭大了就省不下来，养勇更费
    q_need = s.p_tax * (.1 + .002 * s.p_work + .004 * s.p_arm)
    q_spend = min(q_need, q_have * .4)
    q_have = q_have - q_spend
    # 手头宽裕就多办些事；贪墨的官，手头宽裕就多装些
    q_more = q_have * .015
    s.p_out = q_spend + q_have * q_leak
    q_have = q_have - q_have * q_leak
    s.p_work = cl(s.p_work + (100 * (q_spend + q_more - s.p_tax * .004 * s.p_arm) / (s.p_tax * .4) + q_ow - s.p_work) * .08, 0, 100)

    # 省债：付息，每月还本三厘；付不出就拖着
    q_due = s.p_debt * (q_rate + 3) / 1200
    q_back = s.p_debt * .003
    s.p_boom = 0
    q_all = q_due + q_back
    if q_have >= q_all:
        q_have = q_have - q_due - q_back
        s.p_debt = s.p_debt - q_back
        s.p_miss = max(s.p_miss - 1, 0)
        s.p_paid = q_due + q_back
    elif q_have < q_all:
        # 有多少付多少，欠的利息滚进本钱
        s.p_miss = s.p_miss + 1
        s.p_debt = s.p_debt + q_due - q_have
        s.p_paid = q_have
        q_have = 0
    if s.p_miss >= 6: s.p_boom = 1
    # 攒够五年钱粮就藏不住了，多出来的花掉
    s.p_pool = s.p_paid - s.p_sold
    s.p_purse = min(q_have, s.p_tax * 60)
    s.p_out = s.p_out + q_have - s.p_purse

    # 实力：有钱、有兵、有人手，要好些年才养得起来，也要好些年才散得掉
    # 官办的厂是督抚自己的本钱：利润抵得上一成钱粮，就添五分实力
    q_t = 6 + .75 * q_take + s.p_arm + q_tp + .1 * s.p_work + cl(40 * s.p_gain / s.p_tax, 0, 14) + cl(s.p_soe, 0, 6) + q_op
    s.p_pow = cl(s.p_pow + (q_t - s.p_pow) * .012, 0, 100)

    # 向心：朝廷有分量、给得起钱，就听话；翅膀硬了、饿久了、地方乱了，就离心
    q_t = 58 + .4 * (q_w - 50) + cl((q_keep - 20) * .6, -10, 8) - .75 * max(s.p_pow - 35, 0) - .25 * max(45 - s.p_work, 0) - 40 * s.p_tur - .1 * max(s.p_graft - 20, 0) + q_tl + q_ol + s.p_fav - cl(q_n4 * 1.5, 0, 8)
    s.p_loy = cl(s.p_loy + (cl(q_t, 0, 100) - s.p_loy) * .04, 0, 100)
    s.p_fav = s.p_fav * .975

    # 胥吏中饱：官俸薄就向百姓伸手；统计硬、长官清，就伸得短些
    q_t = 14 + 1.2 * max(26 - q_take, 0) + .5 * q_th - 3 * q_stat + .1 * max(60 - s.p_work, 0)
    s.p_graft = cl(s.p_graft + (cl(q_t, 0, 60) - s.p_graft) * .03, 0, 60)

    # 瞒报：穷的瞒亏空，考成看什么就在什么上头造假；统计衙门硬，瞒得就少
    q_t = 18 + q_th + 1.6 * max(24 - q_take, 0) + .2 * max(50 - s.p_loy, 0) - 6 * q_stat + q_oh
    if q_goal == 1: q_t = q_t + 8
    if q_goal == 2: q_t = q_t + 40 * s.p_tur
    s.p_hide = cl(s.p_hide + (cl(q_t, 0, 95) - s.p_hide) * .04, 0, 100)

    # 抗命：又离心又有本钱，才一级级往上走；缺一头就慢慢退回来。每级至少熬半年
    s.p_age = s.p_age + 1
    q_l = 48
    q_p = 32
    if s.p_stage == 1:
        q_l = 40
        q_p = 42
    if s.p_stage == 2:
        q_l = 32
        q_p = 52
    if s.p_stage == 3:
        q_l = 22
        q_p = 62
    if s.p_stage < 4 and s.p_age >= 6 and s.p_loy < q_l and s.p_pow > q_p:
        s.p_stage = s.p_stage + 1
        s.p_age = 0
    # 退：比进来时的门槛再宽出一截
    q_l = 100
    q_p = 0
    if s.p_stage == 1:
        q_l = 54
        q_p = 26
    if s.p_stage == 2:
        q_l = 46
        q_p = 36
    if s.p_stage == 3:
        q_l = 38
        q_p = 46
    if s.p_stage == 4:
        q_l = 28
        q_p = 56
    if s.p_stage > 0 and s.p_age >= 6 and (s.p_loy > q_l or s.p_pow < q_p):
        s.p_stage = s.p_stage - 1
        s.p_age = 0


# ---- 一国 ----
TYPES = [1, 2, 3, 4, 5]; WT = [22, 28, 14, 26, 10]
COST = 200000


class N:
    def __init__(s, n=28, r=random):
        s.p = [P(25000 * math.exp(r.gauss(0, .5))) for _ in range(n)]
        s.sys, s.gov, s.aim = '任', [.5, .3, .2, 0, 0, 0], None  # 官制；执政各家的分量；朝廷存心扶持哪一家
        s.keep, s.w, s.war, s.land, s.rate, s.goal, s.stat, s.Y, s.moral = 25, 50, 0, 1, 8, 2, 0, 100, 0
        s.base = sum(x.p_tax for x in s.p)
        s.kcd = 0; s.moves = 0; s.fac = {}; s.born = 0; s.feud = False; s.fmax = 0; s.avoid = False; s.nofac = False; s.slump = False; s.hot = 0; s.m = 0; s.way = 0; s.fund = 0
        for x in s.p: pick(s, x, r); x.term = r.randint(1, 60); x.p_loy += r.uniform(-8, 8); x.p_pow += r.uniform(-6, 6)
        # fund：钱庄与商人每月拿得出几家厂的本钱


ENV = {  # 每年打仗的概率、败的分量、朝廷底子、灾荒
    "太平": dict(war=.03, hit=12, w=60, bad=.10), "内忧外患": dict(war=.14, hit=25, w=45, bad=.25), "先乱后治": dict(war=.14, hit=25, w=45, bad=.25)}


def ops(n, r, pol):
    """朝廷每月最多动一省；与脚本 hb_p_ai 同一套规则。pol 1 收权 2 放权 3 看省下菜"""
    lim = {1: 1, 2: 3, 3: 1}[pol]
    if n.sys in '选公世': lim = 3
    x = max((x for x in n.p if x.cd <= 0), key=lambda x: x.p_stage * 100 + x.p_pow - x.p_loy, default=None)
    if x and x.p_stage >= lim:
        x.cd = 36; n.moves += 1
        if x.p_stage >= 3 and r.random() < .5: x.p_fav = cl(x.p_fav - 10, -40, 40)
        else:
            sting(n, x, 4); pick(n, x, r); d = {'选': -3, '公': -3, '世': 0}.get(n.sys, 15); x.p_loy = cl(x.p_loy + d, 0, 100)
            if d <= 0:  # 弹劾选出来的、撕破世家的脸：别省都看着
                for y in n.p: y.p_fav = cl(y.p_fav - (4 if n.sys == '世' else 2), -40, 40)
            x.p_pow = max(x.p_pow - 5, 0); x.p_work *= .6
        return
    x = max((x for x in n.p if x.cd <= 0), key=lambda x: x.p_arm, default=None)
    if pol != 2 and x and x.p_arm > 0 and x.p_tur < .1 and x.p_stage < 2 and n.war <= 0:
        x.cd = 24; x.p_arm = max(x.p_arm - 12, 0); x.p_fav = cl(x.p_fav - 10, -40, 40); x.p_tur = min(x.p_tur + .05, 1); n.moves += 1


def adapt(n, m, r):
    """随局势收放：一年一议。枝强干弱就收，地方干枯就放，一次五分"""
    if m % 12: return
    av = lambda f: sum(getattr(x, f) * x.p_tax for x in n.p) / n.base
    old = n.keep
    if av("p_pow") > 42 or sum(x.p_stage >= 2 for x in n.p) >= 4: n.keep = max(n.keep - 5, 15)
    elif av("p_work") < 60 and av("p_pow") < 36: n.keep = min(n.keep + 5, 40)
    shift(n, old)


def shift(n, old):
    for x in n.p:
        x.p_fav = cl(x.p_fav - (old - n.keep) * .6 * (.4 + x.p_pow / 60) if n.keep < old else x.p_fav + (n.keep - old) * .4, -40, 40)


def fixed(k):
    def f(n, m, r):
        if m % 12 == 0 and n.keep != k: old = n.keep; n.keep += cl(k - n.keep, -5, 5); shift(n, old)
    return f


# 名字：(留成怎么定, 方针（0 = 不管各省）, 准不准办团练)
POL = {"高留成": (fixed(45), 0, 1), "低留成": (fixed(10), 0, 0), "随局势收放": (adapt, 3, 1), "不动二成五": (fixed(25), 0, 1), "收权（委派）": (fixed(15), 1, 0), "放权（委派）": (fixed(40), 2, 1)}
WAY = {"": 0, "官办": 1, "官督": 2, "商办": 3}


def pick(n, x, r, sysm=None):
    """督抚出缺，按官制补人。任命：执政各家按分量抽；选举：本省各家按占比抽，最大的大致胜出"""
    m = sysm or n.sys
    if m == "选": w = [v * v for v in x.sh]; x.term = 48
    elif m == "军": w = [0, 0, 1, 0, 0, 0]; x.term = 60
    elif m == "世": w = [1, 0, 0, 0, 0, 0]; x.term = r.randint(144, 360)
    elif m == "公": w = [.02 * v * v for v in x.sh[:5]] + [x.sh[5] ** 2]; x.term = 24
    else: w = [n.gov[i] ** 1.5 for i in range(6)]; x.term = 60
    x.ig = r.choices(range(6), w)[0]; x.p_type = r.choices(TYPES, TY[x.ig])[0]; x.ten = 0; x.fac = 0
    if m == '公' or n.nofac: return
    # 荐人：哪一派势大，新官是他门生的机会就大
    q = r.random() * 100 * (1.7 if n.avoid else 1)
    for i, f in n.fac.items():
        v = .7 * min(f['pow'], 25) + 6
        if q < v: x.fac = i; break
        q -= v


def facs(n, r):
    """人情网，与脚本 hb_p_facs 同一套规矩：连任四年、实力过人便自成一派；头领走了，朝廷压得住就散；两派相当便斗"""
    tot = sum(x.p_pow * x.p_tax for x in n.p)
    for i in list(n.fac):
        g = [x for x in n.p if x.fac == i]; f = n.fac[i]
        if not g: del n.fac[i]; continue
        if f['head'].fac != i:
            if r.random() * 100 < n.w:
                del n.fac[i]
                for x in g: x.fac = 0
                continue
            f['head'] = max(g, key=lambda x: x.p_pow)
        f['pow'] = 100 * sum(x.p_pow * x.p_tax for x in g) / tot; f['loy'] = sum(x.p_loy * x.p_tax for x in g) / sum(x.p_tax for x in g)
    c = [x for x in n.p if x.fac == 0 and x.ten >= 48 and x.p_pow >= 45]
    if n.m % 3 == 2 and len(n.fac) < 4 and c and r.random() < .12 and n.sys != '公' and not n.nofac:
        x = r.choice(c); i = min(set(range(1, 5)) - set(n.fac)); n.fac[i] = dict(head=x, pow=4, loy=x.p_loy); x.fac = i; n.born += 1
        for g in ([y for y in n.p if y.fac == 0 and y.ig == x.ig], [y for y in n.p if y.fac == 0 and y.ig == x.ig], [y for y in n.p if y.fac == 0 and y.p_type == x.p_type]):
            if g: r.choice(g).fac = i
    n.feud = sum(f['pow'] >= 18 for f in n.fac.values()) >= 2; n.fmax = max([f['pow'] for f in n.fac.values()], default=0)


def sting(n, x, k):
    for y in n.p:
        if x.fac and y.fac == x.fac: y.p_fav = cl(y.p_fav - k, -40, 40); y.p_hide = min(y.p_hide + 4, 100)


def offs(n, x):
    """官制给四样的加减。选举的官：当地人认，办事实在，却不看朝廷脸色；任命的官反过来；与执政不同家，政令打折"""
    top = max(range(6), key=lambda i: x.sh[i]); fit = x.sh[x.ig] / max(x.sh) * 2 - 1
    x.fit = fit
    if n.sys == "选": o = [-7, 8, -8, 3]
    elif n.sys == "世": o = [cl(.4 * (n.w - 48), -14, 10), -6, 3, 2 + min(x.ten / 24, 12)]
    elif n.sys == "公": o = [8 - 90 * x.p_tur, 6 - min(60 * x.p_tur, 25), -6, -2]
    elif n.sys == "军": o = [-3, 2, 4, 10]
    else: o = [4, 0, 0, 0]
    if n.gov[x.ig] <= 0: o[0] -= 6
    o[1] += 5 * fit
    if n.feud: o[1] -= 5; o[2] -= 5
    if n.avoid: o[0] += 3; o[1] -= 5
    if x.fac: o[0] += cl(.2 * (n.fac[x.fac]['loy'] - x.p_loy), -8, 8); o[1] += 3; o[2] += 6; o[3] += 3
    return o


def way(n, x):
    """这一家厂怎么办：1 官办 2 官督商办 3 商办。朝廷没有定规矩，就看督抚性情与本钱"""
    if n.way: return n.way
    a = AX[x.ig]
    return 3 if a.get('mkt', 0) >= 2 else 1 if a.get('arm', 0) or x.p_type == 2 and x.p_pow > 30 else 2


YK = [.7, 1.15, .4, .8, .8]  # 同样二十万两，对产值的好处；军工多半打了水漂，学堂见效在后头


def grow(x, c):
    """投了哪一类，哪一家更得势：地里的钱养地主，机器养实业家……这就是那个会自己转的圈"""
    x.cats[c] += 1; x.sh[GAIN[c]] += .012; k = sum(x.sh); x.sh = [v / k for v in x.sh]


def mind(n, x, r):
    """督抚这个月的主意：办厂、借债、养兵、赈济、瞒报，挑一件（抽厘、讨协饷归省市模块）。返回新办的厂数"""
    x.p_soe *= .9975; x.p_shr *= .9975  # 厂会老，约二十年折半
    t = x.p_type; buy = cl(n.land - 1.15, 0, 1) * .25
    cap = x.p_tax * (9 + (8 if n.goal == 1 else 0) + (6 if t == 3 else 0) + .1 * n.moral + 60 * buy)
    if n.m % 3 != x.slot: return 0  # 一季拿一次主意，各省错开
    w = {0: 12}
    if x.p_miss == 0 and x.p_stage < 4 and n.fund >= 1 and x.p_tur < .5: w[1] = 15 + (15 if t == 3 else -10 if t == 4 else 0) + (10 if n.goal == 1 else 0)
    if x.p_purse < x.p_tax * .5 and x.p_miss == 0 and x.p_debt < cap * .4: w[2] = 4 + (6 if t == 2 else 0)
    if (t == 5 or x.p_stage >= 2) and x.p_arm < 30 and x.p_purse > x.p_tax * 2: w[4] = 6 if t == 5 else 2
    if x.p_tur > .12 and x.p_purse > x.p_tax * 1.5: w[5] = {1: 25, 4: 12}.get(t, 5)
    if x.p_tur > .1 or x.p_miss > 0 or t == 2: w[6] = 8 if t == 2 else 3 if n.goal == 2 else 1.5
    k = r.choices(list(w), list(w.values()))[0]
    if k == 2: x.p_debt += 3 * x.p_tax; x.p_purse += 3 * x.p_tax
    elif k == 4: x.p_purse -= x.p_tax; x.p_arm = min(x.p_arm + 3, 50)
    elif k == 5: x.p_purse -= x.p_tax; x.p_tur *= .8; x.p_loy = min(x.p_loy + 1, 100)
    elif k == 6: x.p_hide = min(x.p_hide + 5, 100)
    if k == 5: x.sh[1] += .002
    if k != 1: return 0
    # 投什么，看当家的信什么；考成重产出时大家都往工厂上靠
    a = AX[x.ig]; c = [10 + 25 * a.get('land', 0), 10 + 25 * a.get('mkt', 0) + (15 if n.goal == 1 else 0) - 5 * a.get('land', 0), 3 + 25 * a.get('arm', 0), 3 + 20 * a.get('edu', 0), 5 + 25 * a.get('eq', 0) + 8 * a.get('rel', 0)]
    c = r.choices(range(5), [max(v, 0) for v in c])[0]
    brave = max(1 - 9 * x.p_tur, 0) * (.3 if n.war else 1) * (.25 if n.slump else 1.2)  # 地方一乱、朝廷一打仗，商人就把银子收起来
    w = way(n, x)
    if w == 1 and x.p_purse > .3 * COST and x.p_debt + .7 * COST < cap:
        x.p_purse -= .3 * COST; x.p_debt += .7 * COST; x.p_soe += 1; n.fund -= .7; n.Y *= 1 + (.0004 if n.slump else .0002) * YK[c]; grow(x, c); return 1
    if w == 2 and x.p_purse > .3 * COST and r.random() < max(1 - .3 * x.p_shr, 0) * brave:
        x.p_purse -= .3 * COST; x.p_shr += .3; n.fund -= .7; n.Y *= 1 + (1.00027 - 1) * YK[c]; grow(x, c); return 1
    if w == 3 and r.random() < .5 * brave: n.fund -= 1; n.hot += 1; n.Y *= 1 + (1.0003 - 1) * YK[c]; grow(x, c); return 1
    return 0


def seize(x):
    """赖账：债主先收厂，折半作价；不够的才成坏账"""
    k = min(x.p_soe, x.p_debt / (COST * .5)); x.p_soe -= k; x.p_debt -= k * COST * .5
    x.p_debt *= .3; x.p_miss = 0; x.p_fav = cl(x.p_fav - 5, -40, 40)



def run(pol, env, seed, years=100, trace=False):
    r = random.Random(seed); n = N(r=r); pol, _, wy = pol.partition('+'); sy = wy[-1:] if wy[-1:] in tuple('选军扶世公避独') else ''; wy = wy[:-1] if sy else wy; f, op, mil = POL[pol]; n.goal = 1 if pol[0] in '高放' else 2; n.way = WAY[wy]; n.sys = sy if sy and sy in '选军世公' else '任'; n.avoid = sy == '避'; n.nofac = sy == '独'
    if sy == '扶': n.aim = 4; n.cost = 8; n.gov = [.25, .1, .1, .15, .4, 0]
    E = dict(ENV[env]); E['w'] -= getattr(n, 'cost', 0)  # 不用地主而用实业，地主不买账，朝廷分量就减
    for i, x in enumerate(n.p): x.slot = i % 3
    H = []; built = booms = early = 0; phase = r.random() * 9
    for m in range(years * 12):
        if env == "先乱后治" and m == 480: E = dict(ENV["太平"])
        f(n, m, r); n.m = m
        if n.war > 0: n.war -= 1
        elif r.random() < E["war"] / 12: n.war = 24; n.w -= E["hit"] * r.random() * 1.6
        n.land = 1 + .55 * math.sin(m / 12 / 9 * 6.283 + phase) + .1 * r.uniform(-1, 1)
        k = n.base; rev = 0; take = 0
        n4 = sum(x.p_stage == 4 for x in n.p)
        ret = .10 + .09 * math.sin(m / 12 / 11 * 6.283 + phase * 2) - (.04 if n.war else 0)  # 厂子一年回报几成，跟着市面走
        # 商人看市面好才来，来便一窝蜂；市面一转，近几年赶着盖的都卖不掉。官办不看市面，淡季照样开工
        n.slump = ret < .05; n.hot *= .98
        if n.slump: n.Y *= 1 - 2.2e-5 * n.hot; n.w -= .004 * n.hot
        got = getattr(n, "got", 75)
        n.w += (E["w"] + .5 * (got - 72) - (8 if n.war else 0) - (6 if n.fmax > 32 else 0) - n.w) * .02; n.w = cl(n.w, 0, 100)
        for x in n.p:
            x.cd -= 1
            # 动乱：没人修河放赈就乱；乱了准办团练，平得快
            t = cl(.02 + .001 * max(x.p_graft - 20, 0) + .0045 * max(45 - x.p_work, 0) + .03 * x.p_stage + (.06 if n.war else 0) - .004 * x.p_arm, 0, 1)
            x.p_tur = cl(x.p_tur + (t - x.p_tur) * .06, 0, 1)
            if r.random() < E["bad"] / 12: x.p_tur = min(x.p_tur + .3 * (1.3 - x.p_work / 100) * r.random(), 1)
            if mil and x.p_tur > .3 and x.p_arm < 25 and r.random() < .1: x.p_arm = min(x.p_arm + 12, 50); x.p_pow = min(x.p_pow + 6, 100)
            x.term -= 1; x.ten += 1
            if n.sys == '公' and x.p_tur > .25 and x.ten >= 6: x.term = 0
            if x.term <= 0 and n.sys in '任军' and x.fac and n.fac[x.fac]['head'] is x and x.p_pow >= 40 and r.random() * 100 < 110 - n.w: x.term = 60  # 一派之首，门生联名请留
            if x.term <= 0 and (x.p_stage < 3 or n.sys not in "任军"): pick(n, x, r); x.p_fav *= .5
            # 有选举的国家，执政各家也跟着各省的势力慢慢变
            n.fund = min(n.fund + (.2 if n.sys == '公' else .5) * n.Y / 100 / len(n.p), 6)
            # 官办用人唯亲，办得越多越散漫，打仗时却有军需可做；官督商办，省里分三成股
            x.p_gain = COST / 12 * (x.p_soe * (ret + (.06 if n.war else 0) - .01 - .005 * x.p_soe) + x.p_shr * (ret - .01))
            old = x.p_purse; prov(x, n.keep, n.w, cl(n.land - 1.15, 0, 1) * .25, n.rate, n.goal, n.stat, n4, *offs(n, x), 1)
            built += mind(n, x, r)
            if x.p_boom: booms += 1; seize(x)
            q = min(x.p_keep + [0, 0, 8, 20, 40][x.p_stage], 90); rev += x.p_tax * (100 - q) / 100 * (1 - .5 * x.p_tur)
        if op: ops(n, r, op)
        facs(n, r); fe = getattr(n, 'fe', 0) + n.feud; n.fe = fe; n.fm = getattr(n, 'fm', 0) + n.fmax
        n.got = 100 * rev / n.base
        if m == 239: early = built
        w = lambda f: sum(getattr(x, f) * x.p_tax for x in n.p) / n.base
        g = (w("p_work") - 50) / 50 * .015 - .06 * w("p_tur") - .025 * n4 / len(n.p); n.Y *= 1 + (g + .012) / 12
        H.append((n.got * n.Y / 100, w("p_work"), w("p_tur"), sum(x.p_stage >= 2 for x in n.p), sum(x.p_stage >= 3 for x in n.p), n4, w("p_hide"), w("p_loy"), w("p_pow"), sum(x.p_debt for x in n.p) / n.base / 12, n.keep, n.Y, n.w, n.got, sum(x.p_purse for x in n.p) / n.base, 100 * sum(x.p_gain for x in n.p) / n.base, sum(x.p_soe for x in n.p), 100 * sum(max(x.sh) for x in n.p) / len(n.p), 100 * sum(x.sh[4] for x in n.p) / len(n.p), w("p_graft"), w("p_exec")))
        if trace and m % 24 == 0: h = H[-1]; print(f"{1836 + m // 12} 留{h[10]:2} 到京{h[13]:3.0f}% 分量{h[12]:3.0f} 办事{h[1]:3.0f} 乱{h[2]:.2f} 截留{h[3]:2} 抗命{h[4]:2} 割据{h[5]:2} 瞒{h[6]:3.0f} 向心{h[7]:3.0f} 实力{h[8]:3.0f} 省债{h[9]:.2f}年 产{h[11]:.0f}")
        for x in n.p:
            for v in vars(x).values(): assert isinstance(v, list) or v == v and abs(v) < 1e9
    n.early = early
    return H, built, booms, n


def translate():
    import hubu_gen as G
    src = Path(__file__).read_text(encoding="utf-8")
    fn = next(x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name == "prov")
    # min(a, b) 原译法没有，这里改写成 cl
    class T(ast.NodeTransformer):
        def visit_Call(self, c):
            self.generic_visit(c)
            return c
    old = G.chain
    def chain(e):
        if isinstance(e, ast.Call) and e.func.id == "min": return old(e.args[0]) + ["max = " + G.val(e.args[1])]
        return old(e)
    G.chain = chain
    out = ["# 由 tools/hubu_prov_sim.py --gen 从 prov() 生成，请勿手改；要调参数，改 prov() 再重新生成",
           "# state scope。进来前由 hb_prov 设好 local_var:hb_q_keep q_w q_buy q_rate q_goal q_stat q_n4", "", "hb_p_model = {"]
    out += G.block(fn.body[1:], src.split("\n"), 1, [fn.body[0].end_lineno]) + ["}"]
    p = Path(__file__).resolve().parent.parent / "mod/hubu_difang/common/scripted_effects/hb_prov_model.txt"
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text("\n".join(out) + "\n", encoding="utf-8-sig", newline="\n")
    print("已写", p, len(out), "行")


def check(log):
    f = lambda l: {k: float(v.replace(",", "")) for k, v in re.findall(r"(\w+)=(-?[\d.,]+)", l)}
    last, worst, n = {}, {}, 0
    for l in open(log, encoding="utf-8-sig", errors="replace"):
        if "ERROR" in l: continue
        if "HBU|" in l: last[l.split("|")[2]] = f(l)
        elif "HBV|" in l and l.split("|")[2] in last:
            x, y = last.pop(l.split("|")[2]), f(l); s = P(); s.__dict__.update({"p_" + k: v for k, v in x.items() if k[:2] != "q_"})
            prov(s, *(x[k] for k in "q_kset q_w q_buy q_rate q_goal q_stat q_n4 q_ol q_ow q_oh q_op q_tk".split())); n += 1
            for k in "loy pow hide work purse debt miss stage age fav boom pool out graft exec keep".split():
                a, b = getattr(s, "p_" + k), y[k]; d = abs(a - b) / (max(abs(b), 1) if k in ("purse", "debt", "pool", "out") else 1)
                if d > worst.get(k, (-1,))[0]: worst[k] = (d, l.split("|")[1:3], round(a, 3), b)
    print(f"核对 {n} 省月，各项最大差（钱按比例）")
    for k, v in worst.items(): print(f"  {k:6} 差 {v[0]:.5f} {v[1]} 双胞胎 {v[2]} 脚本 {v[3]}")


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seeds", type=int, default=30); a.add_argument("--policy", nargs="*", default=list(POL)); a.add_argument("--env", nargs="*", default=list(ENV))
    a.add_argument("--trace", type=int); a.add_argument("--gen", action="store_true"); a.add_argument("--check"); o = a.parse_args()
    if o.gen: return translate()
    if o.check: return check(o.check)
    if o.trace is not None: run(o.policy[0], o.env[0], o.trace, trace=True); return
    for e in o.env:
        print(f"\n【{e}】{o.seeds} 个种子 × 百年 × 28 省，按钱粮加权")
        for p in o.policy:
            R = [run(p, e, sd) for sd in range(o.seeds)]; M = lambda i: st.mean(x[i] for H, *_ in R for x in H)
            brk = [next((m / 12 for m, x in enumerate(H) if x[5] >= 3), None) for H, *_ in R]; b = [x for x in brk if x is not None]
            print(f"  {p:<8} 到京 {M(13):3.0f}% 折实·前二十年 {st.mean(x[0] for H, *_ in R for x in H[:240]):3.0f} 百年 {M(0):4.0f} 办事 {M(1):3.0f} 乱 {M(2):.3f} 截留以上 {M(3):4.1f} 抗命以上 {M(4):4.1f} 割据 {M(5):4.1f} 瞒 {M(6):3.0f} 中饱 {M(19):2.0f} 成色 {M(20):2.0f} 向心 {M(7):3.0f} 实力 {M(8):3.0f} 省债 {M(9):.2f}年 省库 {M(14):.1f}月 厂利 {M(15):+.1f}% | 当地首户占比 末年 {st.mean(H[-1][17] for H, *_ in R):.0f}% 实业 {st.mean(H[-1][18] for H, *_ in R):.0f}% | 三省割据 {len(b)}/{len(R)} 局{f'，中位第 {st.median(b):.0f} 年' if b else ''} | 每十年 工程 前二十年 {st.mean(x[3].early for x in R) / 2:.0f} 百年 {st.mean(x[1] for x in R) / 10:.0f} 暴雷 {st.mean(x[2] for x in R) / 10:.1f} 动省 {st.mean(x[3].moves for x in R) / 10:.0f} | 起过几派 {st.mean(x[3].born for x in R):.1f} 最大一派占 {st.mean(x[3].fm for x in R) / 1200:.0f}% 相斗 {st.mean(x[3].fe for x in R) / 12:.0f} 年 | 百年产值 {st.median(x[3].Y for x in R):.0f}")


if __name__ == "__main__": main()
