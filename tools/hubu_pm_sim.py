"""省市模块的 Python 双胞胎：pmonth() 与 mod/hubu_difang/common/scripted_effects/hb_pm_model.txt 是同一套方程。

一国 28 省，每月依次跑 core()（全国六刻度，hubu_sim）→ pmonth()（省的四刻度）→ prov()（省的账本与督抚，hubu_prov_sim）。
用法：python -X utf8 tools/hubu_pm_sim.py [--seeds 20] [--policy 放任 ...] [--trace 种子]
      --gen    把 pmonth() 逐句译成脚本；改了 pmonth() 就重跑
      --check debug.log   拿实机 QX/QY 行逐省逐月核对
"""
import argparse, sys, ast, inspect, math, random, re, statistics as st
from pathlib import Path
import hubu_sim as C
import hubu_prov_sim as D


def cl(x, a, b): return a if x < a else b if x > b else x


class P(D.P):
    """一省。pm_xxx 对应 state 上的 hb_pm_xxx，p_xxx 归央地模块"""
    def __init__(s, tax=25000):
        super().__init__(tax)
        s.pm_liq, s.pm_biz, s.pm_mood, s.pm_lheat, s.pm_land = 50, 50, 50, 1, 50  # 银根 市面 民情 地价热度 地价（0–100）
        s.pm_rel, s.pm_vul, s.pm_load, s.pm_att = 1, .5, 25, 0             # 地价比全国高几成；底子有多虚；底子虚×银根；招银子的本事
        s.pm_unit, s.pm_w = 0, 0                            # 银根一分值几镑；上月的这个数
        s.pm_in, s.pm_flow = 0, 0                           # 外面运进来的银子（协饷等）；本月净流入（镑）
        s.pm_z, s.pm_run, s.pm_new, s.pm_cool = 0, 0, 0, 0  # 风声；挤兑还剩几月；1 本月起了挤兑 2 起了但被省库压住；几月内不再挤
        s.pm_lijin, s.pm_nlj, s.pm_lijin_rev = 0, 0, 0      # 厘金几级；邻省平均几级；本月收了多少镑
        s.pm_save, s.pm_out, s.pm_dice = 0, 0, 1            # 省库救钱庄的钱；产出加减 %；骰子
        s.pm_gdp, s.pm_rich, s.pm_prof, s.pm_port, s.pm_ease = 0, 0, 0, 0, 0  # 读来的真数：年产值、人均富过全国几成、厂利厚薄、口岸、日子比盼头好几分
        s.pm_sky, s.pm_fed, s.pm_hurt = 0, 0, 0             # 天时 −1 丰收 0 平常 1–3 灾；1 朝廷拨了仓粮；赈过之后还剩几分灾
        s.pm_relief, s.pm_remit = 0, 0                      # 本月官赈、缓征，都从省库出（镑）
        s.pm_cut, s.pm_comp, s.pm_short, s.pm_lack = 0, 0, 0, 0           # 裁掉（或想设不准）的厘金折几级；本月朝廷补了多少镑；欠饷：缺口抵一成钱粮为 1，再多也到 1；缺口几镑
        s.pm_give, s.pm_worn = 0, 0                         # 本月出协饷几分力（0 没出）；被抽过的亏空，停了要一两年才缓过来
        s.base, s.lvl = 0, 0                                # 只供双胞胎：不算加减的产值、产出水平的加减（实机里由引擎算）
        s.pm_fit = 0                                        # 督抚与当地合不合 −1～1


def pmonth(s, q_liq, q_aliq, q_aatt, q_aload, q_avul, q_arel, q_lheat, q_out, q_phase, q_sev, q_bad, q_pay, q_head, q_frag, q_ban, q_paid):
    """一省一月。q_a… 是上月各省按产值加权的平均。只许用：赋值、加减乘除、cl/max/min、if/elif、比较与 and/or（逐句译成脚本）。"""
    # 零、天时。厂田减产引擎自己会算，这里只管它不知道的：赈济掏空省库，买外省的粮银子外流，欠账收不回来
    s.pm_relief = 0
    s.pm_remit = 0
    s.pm_hurt = 0
    if s.pm_sky > 0:
        # 小灾地方上自己扛得过去，大灾翻着倍地要银子；有仓粮就只出运费和粥棚
        q_t = .07 * s.p_tax * s.pm_sky * s.pm_sky
        q_g = .6 * s.pm_fed
        s.pm_relief = cl(q_t * (1 - q_g), 0, max(.4 * s.p_purse, 0))
        s.pm_remit = .015 * s.p_tax * s.pm_sky * s.pm_sky
        s.pm_hurt = .33 * s.pm_sky * s.pm_sky * (1 - .75 * cl(q_g + s.pm_relief / max(q_t, 1), 0, 1))

    # 一、银根。银子往招得住它的地方流：各省流进流出按上月的账算，加起来正好是零
    q_t = .02 * (s.pm_att - q_aatt) * s.pm_w
    s.pm_flow = q_t + s.pm_in
    s.pm_in = 0
    s.pm_unit = max(s.pm_gdp * .002, 10)
    # 全国的松紧由内核定，这里只分摊：松时人人有份，紧时底子虚的多担。摊下去加起来恰是全国那个数，也不会摊穿
    q_d = q_liq - q_aliq
    if q_d < 0: q_d = q_d * s.pm_load / max(q_aload, .5)
    s.pm_liq = cl(s.pm_liq + s.pm_flow / s.pm_unit + q_d, 0, 100)

    # 二、市面：厂利厚薄是读来的，银根、关卡、动乱、挤兑再加减
    q_t = 50 + s.pm_prof + .35 * (s.pm_liq - 50) + 1.2 * q_out - 3 * s.pm_lijin - 1.5 * s.pm_nlj - 60 * s.p_tur
    if s.pm_run > 0: q_t = q_t - 12
    s.pm_biz = cl(s.pm_biz + (cl(q_t, 0, 100) - s.pm_biz) * .12, 0, 100)

    # 三、地价：银子多、市面旺、人有钱的地方贵。各省平均下来就是全国的地价
    q_t = cl(1 + .008 * (s.pm_liq - 50) + .006 * (s.pm_biz - 50) + .15 * s.pm_rich - .3 * s.p_tur, .4, 2.2)
    s.pm_rel = s.pm_rel + (q_t - s.pm_rel) * .1
    s.pm_lheat = cl(q_lheat * s.pm_rel / max(q_arel, .3), .3, 5)
    s.pm_land = 100 * s.pm_lheat / (1 + s.pm_lheat)

    # 四、民情：日子比盼头好还是差、乱不乱、有没有灾、衙门办不办事、督抚合不合当地的意、人头税重不重
    q_t = 55 + 4 * s.pm_ease - 90 * s.p_tur - 10 * s.pm_hurt + .15 * (s.p_work - 50) + 8 * s.pm_fit - q_head
    if s.pm_run > 0: q_t = q_t - 8
    if s.pm_sky < 0: q_t = q_t + 5
    q_t = (cl(q_t, 0, 100) - s.pm_mood) * .15
    # 人心坏得快，好得慢
    if q_t < 0: q_t = q_t * 2
    s.pm_mood = cl(s.pm_mood + q_t, 0, 100)

    # 五、底子：手里没现银、欠债多、地价虚高、全国坏账多、炒得凶、灾后欠账收不回，钱庄就虚
    s.pm_vul = cl(.25 + .016 * max(50 - s.pm_liq, 0) + .3 * cl(s.p_debt / (s.p_tax * 24), 0, 1.5) + .35 * max(s.pm_lheat - 1.1, 0) + .02 * cl(q_bad, 0, 20) + .4 * cl(q_frag - .3, 0, 1) + .15 * s.pm_hurt, .2, 2)
    s.pm_z = cl(s.pm_z * .75, 0, 1.5)
    s.pm_new = 0
    s.pm_save = 0
    s.pm_cool = max(s.pm_cool - 1, 0)
    if s.pm_run > 0:
        s.pm_run = s.pm_run - 1
    elif s.pm_cool <= 0:
        # 底子虚、又听见风声，才挤得起来。全国已在恐慌，虚的省一个个跟着倒
        q_t = cl((s.pm_vul + s.pm_z - 1.05) * .12, 0, .3)
        if q_phase == 4: q_t = q_t + .05 * q_sev * s.pm_vul
        if s.pm_dice < q_t:
            s.pm_new = 1
            s.pm_run = 6
            s.pm_cool = 48
            # 省库厚的当场搬银子上柜台，三天就压住了
            q_t = s.p_tax * 5
            if s.p_purse > q_t and s.p_stage < 4:
                s.pm_new = 2
                s.pm_run = 1
                s.pm_save = s.p_tax * 2

    # 六、厘金：货主从民间的银子里出（q_pay：民间付得起几成，再乘经济制度与税制的轻重）；市面越淡，关卡越收不上钱
    s.pm_lijin_rev = s.pm_lijin * s.pm_gdp * .0006 * cl(s.pm_biz / 50, .3, 1.5) * q_pay

    # 裁厘的缺口。不准设卡时，省库见底的省年年惦记着；不补，省里慢慢裁人省钱，两年多缺口消一半，衙门从此办事少些；朝廷补着，谁也不肯先裁
    q_t = 3 * s.p_tax
    if q_ban > 0 and s.p_stage < 2 and s.pm_lijin <= 0 and s.p_purse < q_t: s.pm_cut = cl(s.pm_cut + .012, 0, 3)
    q_t = s.pm_cut * s.pm_gdp * .0006 * cl(s.pm_biz / 50, .3, 1.5) * q_pay
    s.pm_lack = q_t
    s.pm_comp = q_t * q_paid
    # 扣着钱粮不解的省，不补
    if s.p_stage >= 2: s.pm_comp = 0
    s.pm_short = cl((q_t - s.pm_comp) / max(.1 * s.p_tax, 1), 0, 1)
    if s.pm_comp <= 0: s.pm_cut = s.pm_cut * .975
    if s.pm_cut < .05: s.pm_cut = 0

    # 出协饷的省：周转的银子年年外解，厂子铺子先紧起来；停了也得慢慢缓
    q_t = .06
    if s.pm_give > s.pm_worn: q_t = .12
    s.pm_worn = cl(s.pm_worn + (s.pm_give - s.pm_worn) * q_t, 0, 2)

    # 七、招银子的本事，下月用。富的、旺的、通商的招得来；设卡的、乱的、挤兑的留不住；银子多了利钱薄，又往外走
    s.pm_att = 30 * s.pm_rich + .7 * (s.pm_biz - 50) + 7 * s.pm_port - 3 * s.pm_lijin - 40 * s.p_tur - 1.2 * (s.pm_liq - 50) - 8 * s.pm_hurt
    # 谷贱伤农：粮多了不值钱，换不回银子
    if s.pm_sky < 0: s.pm_att = s.pm_att - 3
    if s.pm_run > 0: s.pm_att = s.pm_att - 60
    s.pm_w = s.pm_unit
    s.pm_load = s.pm_vul * s.pm_liq

    # 八、落到厂里的加减（%）：有银子周转的多开工；全国减产，底子虚的多担、实的少担
    q_t = .05 * (s.pm_liq - q_liq) * (1 + .8 * s.pm_rich)
    if q_out < 0: q_t = q_t + .6 * q_out * (s.pm_vul / max(q_avul, .1) - 1)
    if s.pm_run > 0: q_t = q_t - 3
    s.pm_out = cl(q_t, -8, 4)


# ---- 一国 ----
TYPES, WT = [1, 2, 3, 4, 5], [22, 28, 14, 26, 10]
ARGS = [a for a in inspect.signature(pmonth).parameters][1:]
PARGS = [a for a in inspect.signature(D.prov).parameters][1:]


def prov(q, **k):
    """调央地的 prov()。那边添了本处不认得的参数就报错，免得悄悄当成 0 算歪"""
    k = dict(ol=0, ow=0, oh=0, op=0, tk=1, stat=0, kset=k["keep"]) | k; D.prov(q, *(k[a[2:]] for a in PARGS))


class N:
    def __init__(s, r, n=28):
        s.xy = [(r.random(), r.random()) for _ in range(n)]
        s.p = []
        for x, y in s.xy:
            g = 2.9e6 * math.exp(r.gauss(0, .5)); q = P(g * .0086); q.pm_gdp = q.base = g
            q.port = 1 if x > .8 else 0; q.pc = math.exp(r.gauss(.2 * q.port, .27))  # 人均
            q.pop = g / q.pc; q.p_type = r.choices(TYPES, WT)[0]; q.p_loy += r.uniform(-8, 8); q.p_pow += r.uniform(-6, 6); q.to = q.frm = None; q.luck = q.skt = 0
            s.p.append(q)
        for i, q in enumerate(s.p): q.nb = [s.p[j] for j in sorted(range(n), key=lambda j: math.dist(s.xy[i], s.xy[j]))[1:5]]
        s.keep, s.w, s.goal, s.war, s.spread, s.spcd, s.gran = 25, 50, 2, 0, 0, 0, 3
        s.k = s.p[0].p_tax / s.p[0].pm_gdp; s.g0 = sum(q.pm_gdp for q in s.p)


# 章程：(协饷 0 不派 1 量力 2 多派 3 看着办, 厘金 0 禁 1 听便 2 看着办, 朝廷救不救挤兑, 常平仓存粮几个月)
POL = {"放任": (0, 1, 0, 6), "空仓": (0, 1, 0, 0), "禁厘": (0, 0, 0, 6), "量力协饷": (1, 1, 0, 6), "多派协饷": (2, 1, 0, 6), "禁厘且多派": (2, 0, 0, 6), "逢挤必救": (0, 1, 1, 6), "随局势": (3, 2, 2, 6),
       "廿年裁厘不补": (0, 3, 0, 6), "廿年裁厘国库补": (0, 4, 0, 6), "廿年裁厘且多派": (2, 3, 0, 6)}
LJ0 = 20  # “廿年裁厘”：先听便二十年，卡设满了再裁


# 双胞胎与脚本各写一遍的数，全放在这里；--sync 逐条去脚本里核对，漏写、写岔都报错。名: (值, 说明)
K = dict(aid_share=.1, aid_cap=.4, fav_light=.5, fav_heavy=1.6, fav_got=.2, lost_light=.1, lost_heavy=2.8, strip=4, grudge=.12, grudge_short=.3, relief_cap=.8,
         z_big=.45, z_small=.08, run_conf=25, run_liq=10, spread_at=.15, spread_conf=28, boom_z=.3, rescue=.003, rescue_moral=3,
         out_thr=.01, lj_thr=.006, nlj_thr=.002, short_thr=.045, worn_thr=.02, defy_thr=.012)


def aid(n, lv):
    """一年一派：富省一对一接济穷省。已截留的省叫不动"""
    for q in n.p: q.to = q.frm = None
    if not lv: return
    k = [0, 3, 6][lv]; v = sorted((q for q in n.p), key=lambda q: q.pm_liq + 20 * q.pm_rich)
    don = [q for q in reversed(v) if q.p_stage < 2][:k]; poor = [q for q in v if q not in don][:k]
    for a, b in zip(don, poor): a.to, b.frm, a.lv = b, a, lv


def ops(n, r):
    """督抚的事归央地模块，这里只留一条最简的：每月最多换掉一个截留以上的，三年内不再动他"""
    x = max((x for x in n.p if x.cd <= 0), key=lambda x: x.p_stage * 100 + x.p_pow - x.p_loy, default=None)
    if x and x.p_stage >= 1:
        x.cd = 36
        if x.p_stage >= 3 and r.random() < .5: x.p_fav = cl(x.p_fav - 10, -40, 40)
        else: x.p_type = r.choices(TYPES, WT)[0]; x.p_loy = min(x.p_loy + 15, 100); x.p_pow = max(x.p_pow - 5, 0); x.p_work *= .6


def adapt(n):
    """留成一年一议：枝强就收，地方干枯就放"""
    a = lambda f: sum(getattr(x, f) * x.p_tax for x in n.p) / sum(x.p_tax for x in n.p); d = -5 if a("p_pow") > 42 else 5 if a("p_work") < 60 and a("p_pow") < 36 else 0
    d = cl(n.keep + d, 15, 40) - n.keep; n.keep += d
    for x in n.p: x.p_fav = cl(x.p_fav + (d * .4 if d > 0 else d * .6 * (.4 + x.p_pow / 60)), -40, 40)


def run(pol, seed, years=100, trace=False, bad=False):
    r = random.Random(seed); n = N(r); A, L, R, Q = POL[pol]; s = C.S(); s.dice = random.Random(seed + 999); s.rep = [dict(infl=0, heat=1, phase=1, spec=0)] * 3
    al, aa, ao, av, ar = 50, 0, 25, .5, 1; H = []; ev = dict(run=0, own=0, court=0, nat=0, lead=0, crisis=0, calm=0, pre=0, cost=0); lead = 0; last = -99; ban2, lj2 = 0, 1
    for m in range(years * 12):
        # 全国
        s.depth += cl(C.depth_at(m) - s.depth, -.5, .5); s.moral = max(s.moral - .4, 0); s.idle = .3; s.lheat += (1 + .6 * (s.heat - 1) - s.lheat) * .1
        C.POL["自动驾驶"](s, m); was = s.phase; C.core(s, r.uniform(-1, 1), r.random()); s.rep = s.rep[1:] + [dict(infl=s.infl, heat=s.heat, phase=s.phase, spec=s.spec)]
        if s.phase == 4 and was != 4: ev["crisis"] += 1; ev["lead"] += lead > 0; ev["pre"] += m - last <= 12
        G = sum(q.pm_gdp for q in n.p); pc = G / sum(q.pop for q in n.p); n4 = sum(q.p_stage == 4 for q in n.p)
        if n.war > 0: n.war -= 1
        elif r.random() < (.16 if bad else .06) / 12: n.war = 24; n.w -= (30 if bad else 20) * r.random()
        lvl = A if A < 3 else (1 if n.skew > 9 and n.cen > 52 else 0) if m else 0
        if m % 12 == 0: aid(n, lvl)
        ban2 = max(ban2 - 1, 0)
        if L == 2 and not ban2 and lj2 and m and n.lj > 1.2: ban2 = 60  # 一裁五年，与脚本同
        lj2 = 0 if ban2 else 1
        lj = L if L < 2 else lj2 if L == 2 else m < LJ0 * 12; paid = 1 if L in (2, 4) and not lj else 0; csum = 0
        if m % 12 == 6 and m: adapt(n)
        fav = lambda q, v: setattr(q, "p_fav", cl(q.p_fav + v, -40, 40))
        share = used = sky = 0
        for q in n.p:
            # 读真数（实机里由引擎给）
            q.luck += -q.luck * .04 + r.gauss(0, 1.1); q.pm_rich = cl(q.pm_gdp / q.pop / pc - 1, -1, 1.5); q.pm_port = q.port
            q.pm_gdp = q.base * (1 + q.lvl)
            q.pm_prof = cl(q.luck + 10 * q.pm_rich, -20, 20); q.pm_ease = cl(1.5 * q.pm_rich + .1 * q.luck + s.out * .1, -3, 3)
            q.pm_nlj = sum(b.pm_lijin for b in q.nb) / 4; q.pm_dice = r.random(); q.p_tax = q.pm_gdp * n.k
            # 天时：原版的灾一两省连着来，拖八到二十个月（1836 年实测 236–608 天），多半是小灾
            q.skt = q.skt - 1
            if q.skt <= 0: q.pm_sky = 0
            if q.pm_sky == 0 and r.random() < .004:
                q.pm_sky, q.skt = r.choice((1, 1, 1, 1, 2, 2, 3)), r.randint(8, 22)
                for b in q.nb:
                    if b.pm_sky <= 0 and r.random() < .5: b.pm_sky, b.skt = q.pm_sky, q.skt
            elif q.pm_sky == 0 and r.random() < .006: q.pm_sky, q.skt = -1, 12
            u = q.pm_sky * q.pm_gdp / G if q.pm_sky >= 2 and n.gran - used > 2 else 0; q.pm_fed = 1 if u else 0; used += u
            sky += (q.pm_sky > 0) * q.pm_gdp / G
            # 协饷
            q.pm_give = 0
            if q.to and q.p_stage < 3:
                x = min(q.p_tax * K['aid_share'] * q.lv, q.p_purse * K['aid_cap']); q.pm_in -= x; y = x * (1 - K['lost_light'] * (K['lost_heavy'] if q.lv == 2 else 1)); q.to.pm_in += y; q.p_ext -= x; q.to.p_ext += y; q.pm_give = q.lv if x > 0 else 0; fav(q, -K['fav_heavy'] if q.lv == 2 else -K['fav_light']); fav(q.to, K['fav_got'])
            if not lj and q.p_stage < 2 and q.pm_lijin: fav(q, -K['strip'] * q.pm_lijin); q.pm_cut = min(q.pm_cut + q.pm_lijin, 3); q.pm_lijin = 0
            pmonth(q, s.liq, al, aa, ao, av, ar, s.lheat, s.out, s.phase, s.sev, s.bad, 1, 0, s.frag, 0 if lj else 1, paid)
            q.p_ext += q.pm_comp; csum += q.pm_comp
            q.p_ext += q.pm_lijin_rev - q.pm_save - min(q.pm_relief + q.pm_remit, max(q.p_purse + q.p_ext - q.pm_save, 0) * K['relief_cap'])
            # 挤兑：先惊动邻省，再惊动银子最多的那一省
            if q.pm_new:
                ev["run"] += 1; ev["calm"] += s.phase <= 3; last = m if s.phase <= 3 else last; ev["own"] += q.pm_new == 2
                if q.pm_new == 1 and (R == 1 or R == 2 and q.pm_gdp > 1.3 * G / 28): ev["court"] += 1; ev["cost"] += q.pm_gdp * K['rescue'] / G * 100; q.pm_run = 2; s.moral = cl(s.moral + K['rescue_moral'], 0, 100); q.pm_new = 3
                f = K['z_big'] if q.pm_new == 1 else K['z_small']
                for b in q.nb: b.pm_z += f
                max(n.p, key=lambda b: b.pm_liq * b.pm_gdp).pm_z += f
                if q.pm_new == 1: s.shock_conf -= K['run_conf'] * q.pm_gdp / G; s.shock_liq -= K['run_liq'] * q.pm_gdp / G
            if q.pm_run > 0: share += q.pm_gdp / G
            # 省的账本与督抚
            t = cl(.02 + .0045 * max(45 - q.p_work, 0) + .03 * q.p_stage + (.04 if n.war else 0) + .002 * max(45 - q.pm_mood, 0) - .004 * q.p_arm + .03 * q.pm_short, 0, 1)
            q.p_tur = cl(q.p_tur + (t - q.p_tur) * .06 + (.2 * r.random() if r.random() < .015 else 0), 0, 1)
            if q.p_tur > .3 and q.p_arm < 25 and r.random() < .1: q.p_arm += 12; q.p_pow = min(q.p_pow + 6, 100)
            if q.p_stage < 3 and r.random() < 1 / 72: q.p_type = r.choices(TYPES, WT)[0]; q.p_fav *= .5
            q.cd -= 1; prov(q, keep=n.keep, w=n.w, buy=cl(q.pm_lheat - 1.15, 0, 1) * .25, rate=s.felt, goal=n.goal, n4=n4)
            if q.p_miss == 0 and q.pm_liq > 30 and r.random() < .06 and q.p_purse > 60000 and q.p_debt + 140000 < q.p_tax * 12: q.p_purse -= 60000; q.p_debt += 140000; q.base *= 1.002
            if q.p_boom: q.p_debt *= .3; q.p_miss = 0; q.p_fav = cl(q.p_fav - 5, -40, 40); q.pm_z += K['boom_z']; s.bad += .3
            # 督抚设卡：手头紧的、贪的、不听话的先动手；禁厘时只有截留以上的敢
            d, e = r.random(), r.random()
            if (lj or q.p_stage >= 2) and q.pm_lijin < 3 and d < (.02 if q.p_purse < q.p_tax * 2 else .004) * (2 if q.p_type in (2, 5) else 1): q.pm_lijin += 1; q.pm_cut = max(q.pm_cut - 1, 0)
            elif q.pm_lijin and e < .004: q.pm_lijin -= 1
            # 裁厘断了省里一条财路，年年记着；欠着饷的记得更深
            if not lj and q.p_stage < 2: fav(q, -K['grudge'])
            fav(q, -K['grudge_short'] * q.pm_short)
            # 产出水平（照脚本里挂的修正算；实测该省产出修正 −20%，产值约 −13%，故乘 .65）
            q.lvl = .65 * (K['out_thr'] * q.pm_out - K['lj_thr'] * q.pm_lijin - K['nlj_thr'] * q.pm_nlj - K['short_thr'] * q.pm_short - K['worn_thr'] * q.pm_worn - K['defy_thr'] * q.p_stage) - .0015 * q.pm_lijin - .1 * q.p_tur
            # 增速：衙门办事只管营造快慢；产出少了，再投资也少。都是小数，别让一次性的得失滚成百年的差
            q.base *= 1 + (.012 + .0015 * (q.p_work - 50) / 50 + .012 * q.lvl + .0002 * q.luck - .003 * q.pm_rich) / 12 + r.gauss(0, .0015)
            q.pop *= 1 + (.004 + .006 * q.pm_rich) / 12
        W = sum(q.pm_w for q in n.p); a = lambda f: sum(getattr(q, f) * q.pm_w for q in n.p) / W
        al, aa, ao, av, ar = a("pm_liq"), a("pm_att"), a("pm_load"), a("pm_vul"), a("pm_rel")
        n.gran = max(n.gran * .992 - used, 0) + (.5 if n.gran < Q and r.random() < .3 else 0)
        # 挤兑的省占到一成半，就不再是一省的事
        lead = max(lead - 1, 0)
        if n.spcd > 0: n.spcd -= 1
        if share >= K['spread_at'] and s.phase <= 3 and (n.spread or n.spcd <= 0):
            if not n.spread: ev["nat"] += 1; n.spcd = 60
            n.spread = 1; s.shock_conf -= K['spread_conf']; lead = 6
        else: n.spread = 0
        n.got = 75; n.w = cl(n.w + ((38 if bad else 46) - n.w - (8 if n.war else 0)) * .02, 0, 100); ops(n, r)
        n.skew = sum(abs(q.pm_liq - al) * q.pm_w for q in n.p) / W; n.cen = a("p_loy"); n.lj = a("pm_lijin"); n.base = sum(q.p_tax for q in n.p)
        v = sorted(n.p, key=lambda q: q.pm_gdp / q.pop); lo, hi = v[:9], v[-9:]; mean = lambda z, f: sum(getattr(q, f) for q in z) / len(z)
        silver = sorted((q.pm_liq * q.pm_w for q in n.p), reverse=True)
        _d = [q for q in n.p if q.to]
        H.append(dict(dlvl=100 * sum(-.65 * K['worn_thr'] * q.pm_worn for q in _d) / max(len(_d), 1), comp=100 * csum / (sum(q.pm_gdp for q in n.p) / 12), short=a('pm_short'), skew=n.skew, top5=100 * sum(silver[:5]) / sum(silver), loy=n.cen, hiloy=mean(hi, "p_loy"), n2=sum(q.p_stage >= 2 for q in n.p), n3=sum(q.p_stage >= 3 for q in n.p), dloy=mean([q for q in n.p if q.to] or n.p, "p_loy"), lomood=mean(lo, "pm_mood"), loliq=mean(lo, "pm_liq"), hiliq=mean(hi, "pm_liq"),
                      lj=n.lj, ljrev=100 * sum(q.pm_lijin_rev for q in n.p) / n.base, gap=abs(al - s.liq), lgap=abs(sum(q.pm_lheat * q.pm_w for q in n.p) / W - s.lheat), Y=100 * sum(q.pm_gdp for q in n.p) / n.g0, tur=a("p_tur"), out=a("pm_out"), work=a("p_work"), liq=s.liq, share=share, hurt=sum(q.pm_hurt for q in n.p) / 28, skmood=st.mean([q.pm_mood for q in n.p if q.pm_sky > 1] or [50]), sktur=st.mean([q.p_tur for q in n.p if q.pm_sky > 1] or [.05]),
                      loY=100 * sum(q.pm_gdp for q in lo) / sum(q.pm_gdp for q in n.p), lmin=min(q.pm_liq for q in n.p), lmax=max(q.pm_liq for q in n.p), ratio=mean(hi, "pm_gdp") and st.mean(q.pm_gdp / q.pop for q in hi) / st.mean(q.pm_gdp / q.pop for q in lo)))
        if trace and m % 12 == 0: h = H[-1]; print(f"{1836 + m // 12} 阶段{s.phase} 全国银根{s.liq:3.0f} 偏{h['skew']:4.1f} 穷{h['loliq']:3.0f} 富{h['hiliq']:3.0f} 头五省占{h['top5']:3.0f}% 挤兑{share:4.0%} 厘{h['lj']:.1f} 向心{h['loy']:3.0f} 富省{h['hiloy']:3.0f} 截留{h['n2']} 产{h['Y']:.0f}")
        for q in n.p:
            for k, v in vars(q).items(): assert not isinstance(v, (int, float)) or v == v and abs(v) < 1e10, k
    return H, ev


OUT = "liq biz mood lheat land rel vul load att unit w flow run new cool lijin_rev save out relief remit hurt z cut comp short lack worn".split()
INP = "liq biz mood rel vul load att w in z run cool lijin nlj cut give worn dice gdp rich prof port ease fit sky fed".split()


def translate(write=True):
    import hubu_gen as G
    src = Path(__file__).read_text(encoding="utf-8")
    fn = next(x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name == "pmonth")
    out = ["# 由 tools/hubu_pm_sim.py --gen 从 pmonth() 生成，请勿手改；要调参数，改 pmonth() 再重新生成",
           "# state scope。进来前由 hb_pm_month 设好 local_var:hb_pmq_…（" + " ".join(a[2:] for a in ARGS) + "）", "", "hb_pm_model = {"]
    # 局部量另起前缀，免得冲了央地那边正用着的 hb_q_…
    out += [x.replace("hb_q_", "hb_pmq_") for x in G.block(fn.body[1:], src.split("\n"), 1, [fn.body[0].end_lineno])] + ["}"]
    p = Path(__file__).resolve().parent.parent / "mod/hubu_difang/common/scripted_effects/hb_pm_model.txt"
    if not write: return "\n".join(out) + "\n"
    p.write_text("\n".join(out) + "\n", encoding="utf-8-sig", newline="\n"); print("已写", p, len(out), "行")


def check(log):
    f = lambda l: {k: float(v.replace(",", "")) for k, v in re.findall(r"(\w+)=(-?[\d.,]+)", l)}
    last, worst, n = {}, {}, 0
    for l in open(log, encoding="utf-8-sig", errors="replace"):
        if "ERROR" in l: continue
        k = l.split("|")[2] if l.count("|") > 2 else ""
        if "HBQ|" in l: last[k] = f(l)
        elif "HBR|" in l and k in last:
            x, y = last.pop(k), f(l); s = P(); s.__dict__.update({a if a[:2] == "p_" else "pm_" + a: v for a, v in x.items() if a[:2] != "q_"})
            pmonth(s, *(x[a] for a in ARGS)); n += 1
            for a in OUT:
                u, v = getattr(s, "pm_" + a), y[a]; d = abs(u - v) / max(abs(v), 1)
                if d > worst.get(a, (-1,))[0]: worst[a] = (d, l.split("|")[1:3], round(u, 4), v)
    print(f"核对 {n} 省月，各项最大差（按比例，1 以下按绝对）")
    for a, v in worst.items(): print(f"  {a:9} 差 {v[0]:.5f} {v[1]} 双胞胎 {v[2]} 脚本 {v[3]}")


# 每个数在脚本的哪一条效果（或修正）里、长什么样。圆括号里是数
NUM = r"(-?[\d.]+)"
SYNC = dict(
    aid_share=("hb_pm_aid", rf"hb_pm_aid_out value = \{{ value = var:hb_p_tax multiply = {NUM} multiply = var:hb_pm_lv"),
    aid_cap=("hb_pm_aid", rf"max = \{{ value = var:hb_p_purse multiply = {NUM}"),
    fav_light=("hb_pm_aid", rf"hb_p_fav subtract = \{{ value = {NUM} if"), fav_heavy=("hb_pm_aid", rf"hb_p_fav subtract = .*hb_pm_lv >= 2 \}} value = {NUM}"),
    fav_got=("hb_pm_aid", rf"hb_p_fav add = {NUM}"), lost_light=("hb_pm_aid", rf"local_var:hb_pmq_g multiply = {NUM} if"), lost_heavy=("hb_pm_aid", rf"hb_pm_lv >= 2 \}} multiply = {NUM}"),
    strip=("hb_pm_strip", rf"var:hb_pm_lijin multiply = {NUM}"), grudge=("hb_pm_one", rf"hb_p_fav subtract = {NUM} \}}"), grudge_short=("hb_pm_one", rf"var:hb_pm_short multiply = {NUM}"),
    relief_cap=("hb_pm_one", rf"subtract = var:hb_pm_save multiply = {NUM} min"), boom_z=("hb_pm_one", rf"hb_pm_z add = {NUM}"),
    z_small=("hb_pm_panic", rf"hb_pmq_g value = {NUM}(?s:.*)new = 1"), z_big=("hb_pm_panic", rf"new = 1 \}}\s+set_local_variable = \{{ name = hb_pmq_g value = {NUM}"),
    run_conf=("hb_pm_panic", rf"hb_shock_conf .*multiply = {NUM}"), run_liq=("hb_pm_panic", rf"hb_shock_liq .*multiply = {NUM}"),
    spread_at=("hb_pm_sum", rf"hb_pm_runshare >= {NUM}"), spread_conf=("hb_pm_sum", rf"hb_shock_conf subtract = {NUM}"),
    rescue=("hb_pm_sv_rescue", rf"multiply = {NUM}"), rescue_moral=("hb_do_pm_rescue", rf"hb_moral add = {NUM}"),
    out_thr=("hb_pm_mod_out", rf"throughput_add = {NUM}"), lj_thr=("hb_pm_mod_lijin", rf"throughput_add = {NUM}"), nlj_thr=("hb_pm_mod_nlj", rf"throughput_add = {NUM}"),
    short_thr=("hb_pm_mod_short", rf"throughput_add = {NUM}"), worn_thr=("hb_pm_mod_worn", rf"throughput_add = {NUM}"), defy_thr=("hb_p_mod_defy", rf"throughput_add = {NUM}"))
# 每月自己会跑的效果里，凡碰这些数的，都得在上面登记过；下面几条是只搬钱、不带数的，或双胞胎另有交代的
WATCH = r"hb_p_fav\b|hb_p_favor|hb_shock_\w+|hb_moral|hb_pm_z (?:add|subtract)|name = hb_bad\b|add_radicals|add_loyalists|hb_pm_mood_add"
FREE = {"hb_pm_one": ["add_radicals_in_state = { value = 0.0015"], "hb_pm_panic": ["hb_pm_z add = local_var:hb_pmq_g"]}
MONTHLY = "hb_pm_month hb_pm_input hb_pm_one hb_pm_read hb_pm_weather hb_pm_aid hb_pm_do_lijin hb_pm_undo_lijin hb_pm_panic hb_pm_apply hb_pm_sum hb_pm_strip hb_do_pm_lijin_ban hb_do_pm_rescue hb_pm_ai hb_pm_assign hb_pm_assign_n hb_pm_end_aid hb_pm_pair".split()


def sync():
    """双胞胎与脚本逐条对数：数不同、脚本漏写、脚本里有而双胞胎没登记、生成的方程过期，都算错。"""
    root = Path(__file__).resolve().parent.parent / "mod/hubu_difang/common"; bad = []; body = {}
    for f in ("scripted_effects/hb_pm.txt", "script_values/hb_pm.txt", "static_modifiers/hb_pm.txt", "static_modifiers/hb_prov.txt"):
        t = re.sub(r"[ \t]*#[^\n]*", "", (root / f).read_text(encoding="utf-8-sig"))
        body.update({m[1]: m[0] for m in re.finditer(r"^(\w+) = \{.*?^\}", t, re.M | re.S)})
    src = Path(__file__).read_text(encoding="utf-8")
    for k in K.keys() ^ SYNC.keys(): bad.append(f"{k}：K 与 SYNC 只登记了一边")
    seen = {}
    for k, (fn, rx) in SYNC.items():
        ms = list(re.finditer(rx, body.get(fn, ""))); seen.setdefault(fn, []).extend(m.span() for m in ms)
        if not ms: bad.append(f"{k}：脚本 {fn} 里没有这一条（双胞胎是 {K.get(k)}）")
        for m in ms:
            if abs(abs(float(m[1])) - K.get(k, 1e9)) > 1e-9: bad.append(f"{k}：双胞胎 {K.get(k)}，脚本 {fn} 是 {m[1]}")
        if f"K['{k}']" not in src: bad.append(f"{k}：登记了，双胞胎却没用上")
    for fn in MONTHLY:
        t = body.get(fn)
        if t is None: bad.append(f"脚本里没有 {fn}"); continue
        for m in re.finditer(WATCH, t):
            a = t.rfind("\n", 0, m.start()) + 1; b = t.find("\n", m.end()); line = t[a:b].strip()
            if "clamp_variable" in line or any(x < b and y > a for x, y in seen.get(fn, [])) or any(z in line for z in FREE.get(fn, [])): continue
            bad.append(f"{fn}：双胞胎没有登记 → {line[:110]}")
    if (root / "scripted_effects/hb_pm_model.txt").read_text(encoding="utf-8-sig") != translate(False): bad.append("hb_pm_model.txt 过期，请重跑 --gen")
    print("\n".join(bad) if bad else f"双胞胎与脚本对得上：{len(K)} 个数，{len(MONTHLY)} 条每月效果，方程是最新的"); sys.exit(1 if bad else 0)


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seeds", type=int, default=20); a.add_argument("--policy", nargs="*", default=list(POL)); a.add_argument("--trace", type=int); a.add_argument("--bad", action="store_true", help="乱世：仗多、朝廷分量轻"); a.add_argument("--gen", action="store_true"); a.add_argument("--check"); a.add_argument("--sync", action="store_true", help="双胞胎与脚本逐条对数，每次改动都跑"); o = a.parse_args()
    if o.gen: translate(); return
    if o.sync: return sync()
    if o.check: return check(o.check)
    if o.trace is not None: H, ev = run(o.policy[0], o.trace, trace=True); print(ev); return
    print(f"{o.seeds} 个种子 × 百年 × 28 省，按产值加权")
    for p in o.policy:
        R = [run(p, sd, bad=o.bad) for sd in range(o.seeds)]; M = lambda k, i=0, j=None: st.mean(x[k] for H, _ in R for x in H[i:j]); E = lambda k: st.mean(e[k] for _, e in R)
        print(f"\n【{p}】银子偏聚 前十年 {M('skew', 0, 120):.1f} 后二十年 {M('skew', -240):.1f}；头五省占银 {M('top5', 0, 12):.0f}%→{M('top5', -12):.0f}%；银根 穷三成省 {M('loliq'):.0f} 富三成省 {M('hiliq'):.0f}；人均差距末年 {M('ratio', -12):.2f} 倍；穷省民情 {M('lomood'):.0f}\n"
              f"  向心 {M('loy'):.0f} 其中富省 {M('hiloy'):.0f} 出协饷的省 {M('dloy'):.0f}；截留以上 {M('n2'):.1f} 省 抗命以上 {M('n3'):.1f}；厘金 {M('lj'):.2f} 级 占钱粮 {M('ljrev'):.1f}%；动乱 {M('tur'):.3f}；灾省民情 {M('skmood'):.0f} 动乱 {M('sktur'):.3f} 未解 {M('hurt'):.3f}；百年产值 {st.median(H[-1]['Y'] for H, _ in R):.0f}\n"
              f"  每百年挤兑 {E('run'):.0f} 起（太平时 {E('calm'):.0f}；省库压住 {E('own'):.0f}，朝廷救 {E('court'):.0f}，花掉年产值 {E('cost'):.1f}%），蔓延全国 {E('nat'):.1f} 次；全国恐慌 {E('crisis'):.1f} 次，一年内先有省挤兑的 {E('pre'):.1f} 次，由省里直接引爆 {E('lead'):.1f} 次\n"
              f"  对账：银根最大差 {max(x['gap'] for H, _ in R for x in H[1:]):.2f} 平均 {M('gap'):.3f}；地价最大差 {max(x['lgap'] for H, _ in R for x in H[1:]):.3f}；省银根最低 {min(x['lmin'] for H, _ in R for x in H):.0f} 最高 {max(x['lmax'] for H, _ in R for x in H):.0f}")


if __name__ == "__main__": main()
