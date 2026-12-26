"""户部内核的 Python 双胞胎：与 mod/hubu/common/scripted_effects/hb_core.txt 同一套方程，几秒跑完 100 年 × 多个随机种子。

用法：python -X utf8 tools/hubu_sim.py [--seeds 40] [--policy 放任 ...] [--trace 种子] [--check E:/vic3-test/logs/debug.log]
改参数先改这里、看过结果，再跑 tools/hubu_gen.py 译成脚本。
"""
import argparse, random, re, statistics as st


def cl(x, a, b): return a if x < a else b if x > b else x


class S:
    """一国的全部状态，名字与脚本变量去掉 hb_ 后相同。"""
    def __init__(s):
        s.rate, s.reserve, s.margin, s.felt = 8, 20, 50, 8
        s.credit, s.spec, s.bad, s.liq = 10, 2, 2, 50
        s.fund, s.heat, s.lheat, s.mom = 100, 1, 1, 0
        s.infl, s.price, s.conf, s.phase, s.pm = 0, 100, 60, 1, 0
        s.moral, s.top, s.sev, s.out = 0, 45, 0, 0
        s.depth, s.idle, s.cg, s.forced, s.frag = 20, .2, 0, 0, 0
        s.greed = .2  # 贪心：太平日子攒出来的胆量 0–1.2，恐慌一来就吓没
        # 路线：law_* 由现行法律定（0/1），k_* 是真正起作用的系数，三年里慢慢挪过去
        s.law_cmd = s.law_coop = s.law_lf = s.law_com = s.law_anar = s.law_corp = s.law_leak = 0
        s.k_mkt = s.k_cred = s.k_tool = 1; s.k_plan = s.k_coop = s.k_com = s.k_anar = s.k_corp = s.k_leak = 0
        s.g_mkt = s.g_cred = s.g_tool = 1; s.g_plan = s.g_coop = s.g_com = s.g_anar = 0
        s.trans = s.t_size = s.t_low = s.t_mid = s.t_up = s.comp = s.changed = s.stat = 0
        s.poll = 0
        s.quota, s.drive, s.retreat, s.short, s.fake, s.shock_short = 50, 0, 0, 0, 0, 0
        s.lheat0 = 1; s.levy = 0; s.lost = 0
        s.sol_low = s.sol_mid = s.sol_up = 0; s.rate_slow, s.margin_slow = 8, 50
        s.std = 1; s.par = 100  # 本位 1 银 2 金 3 纸币；par 是金银的本价，物价离它远了就有东西往回拉
        s.shock_conf = s.shock_heat = s.shock_liq = s.shock_infl = 0


def core(s, noise, spark):
    """一个月。noise ∈[-1,1]，spark ∈[0,1)。

    本函数由 tools/hubu_gen.py 逐句译成脚本，所以只许用：赋值、加减乘除、cl/max/min、一层三目、if/elif、比较与 and/or。
    """
    D = s.depth / 100
    # 加息先到银号，再到商号：每月补上差距的八分之一，半年过半，一年八成
    # 没有中枢，官定利率只是一张纸，市面自有一分的行情
    s.felt = s.felt + (s.rate * s.k_tool + 10 * (1 - s.k_tool) - s.felt) / 8
    own = 1 - s.k_plan
    after = s.t_size * s.trans / 36
    # 借钱的真实负担：物价跌，同样的利息更重
    real = s.felt - .7 * s.infl
    ease = cl((8 - real) / 8, -1, 1)
    # 炒家借的是短钱，只看月息贵不贵，不管物价
    carry = cl((8 - s.felt) / 5, -1.5, .4)
    cn = (s.conf - 50) / 50
    duty = s.moral / 100

    # 贪心：没出事的日子越久、钱越便宜、越指望朝廷兜底，胆子长得越快；恐慌一来就吓没
    dg = .0105 * cl(.4 + .8 * cn + 1.4 * carry + .6 * s.idle + 4 * duty, -.8, 2.5)
    if s.phase == 4: dg = -.12 * s.greed
    if s.phase >= 5: dg = 0
    s.greed = cl(s.greed + dg * cl(s.k_mkt, 0, 1.2) - .03 * s.greed * max(1 - s.k_mkt, 0), 0, 1.2)

    # 能放多少款：金融越深越多，准备金越高越少，利息太重也没人敢借；炒作再按杠杆放大，朝廷兜过底便更敢放
    # 准备金厚，挤兑来了撑得住；薄则一挤就倒
    thin = cl(1 + .02 * (20 - s.reserve), .6, 1.4)
    capc = 140 * D * cl(1.4 - s.reserve / 50, .4, 1.3) * (1 + .35 * ease) * s.k_cred
    lev = cl(100 / s.margin, 1, 5)
    capb = 45 * D
    caps = capb * cl(.4 + .3 * lev, .7, 1.9) * (1 + .6 * duty) * s.k_mkt

    # 实业贷款：信心足、钱便宜就借，坏账多就惜贷；恐慌时抽贷
    g = .017 + .025 * cn + .012 * ease - .001 * s.bad
    if s.phase == 4: g = g - .03
    if s.phase == 5: g = g - .01
    room = cl(1 - (s.credit + .5 * s.spec) / capc, -.5, 1)
    if g > 0: g = g * room
    base = max(s.credit, .3 * capc)
    old = s.credit
    # 计划之下，贷款是拨出来的：看额度和胃口，不看利率和信心
    grant = (140 * D * (.2 + .6 * s.quota / 100 + .15 * s.drive) - old) * .04
    s.credit = cl(old + g * base * own + grant * s.k_plan, max(.08 * capc, 1), 200)
    # 一年新增贷款占可放总量几成
    s.cg = s.cg + ((s.credit - old) / capc * 12 - s.cg) * .2

    # 炒作贷款：追涨、便宜钱、闲钱、贪心
    want = caps * cl(.1 + .3 * cn + 5 * s.mom + .4 * carry + .7 * s.greed + .2 * (s.heat - 1) + .3 * s.idle, 0, 1.5)
    if s.phase == 4 or s.phase == 5: want = want * .3
    ds = (want - s.spec) * .05
    if ds < 0: ds = ds * 1.6
    s.spec = cl(s.spec + ds, 0, 100)
    unit = max(capb, 1)
    u = s.spec / unit

    # 热度：追涨、借来的钱、松紧、信心推着走，再往贪心撑得住的高度靠
    amp = .4 + .6 * D
    push = .35 * s.mom + .25 * ds / unit + .01 * carry + .0003 * (s.liq - 50) + .006 * cn + .004 * duty + .04 * noise
    perch = 1 + amp * 1.3 * s.greed * s.greed * (1 + .6 * carry) * s.k_mkt
    amp = amp * (.3 + .7 * cl(s.k_mkt, 0, 1.2))
    dh = amp * push - .03 * (s.heat - perch) + cl(s.shock_heat, -.6, .6)
    if s.phase == 4: dh = dh - amp * s.heat * (.05 + .1 * s.sev)
    if s.phase == 5: dh = dh - amp * .01

    # 强平：跌幅乘杠杆超过一成半，就被迫卖出；卖出再压价，亏空成了钱庄坏账
    drop = cl(0 - dh / s.heat, 0, .9)
    s.forced = cl(drop * lev - .15, 0, .6)
    s.lost = s.forced * s.spec
    s.spec = s.spec - s.lost
    h0 = s.heat
    s.heat = cl(h0 + dh - s.forced * u * .25 * h0, .3, 4)
    s.mom = s.mom + (s.heat - h0 - s.mom) * .2

    # 地价跌，押地的借款跟着烂。金融越浅，押地的越多
    fall = cl((s.lheat0 - s.lheat) / s.lheat0, 0, .5)
    s.lheat0 = s.lheat

    # 坏账：恐慌里实业贷得越多赔得越惨；平时慢慢核销，救过市的烂账拖着不核
    keep = .95
    if s.phase >= 5: keep = .91 + .06 * duty
    hit = 0
    if s.phase == 4: hit = (.4 + s.sev) * (.6 + 1.2 * s.credit / capc)
    if s.phase == 5: hit = .3 * s.sev
    hit = hit * thin
    # 软约束：亏了有朝廷兜，烂账越滚越多，谁也不核销
    keep = keep + (.98 - keep) * s.k_plan
    rot = .25 * s.k_plan * (.4 + s.quota / 100) + .1 * s.k_anar + .25 * s.k_corp
    total = max(s.credit + s.spec, 1)
    s.bad = cl(s.bad * keep + .1 + rot + .03 * max(real - 9, 0) + .008 * max(50 - s.conf, 0) + hit + 40 * s.lost * thin / total + 25 * (1.1 - D) * max(fall - .02, 0), 0, 60)

    # 信心：看涨跌、看坏账、看物价稳不稳
    mood = 4
    if s.phase == 2: mood = 10
    if s.phase == 3: mood = 12
    if s.phase == 4: mood = -25
    if s.phase == 5: mood = -6
    if s.phase == 6: mood = 6
    tc = 52 + mood + 8 * ease + 200 * s.mom + 8 * (s.heat - 1) - .8 * max(s.bad - 3, 0) * (1 - .8 * s.k_plan) - .8 * max(s.infl - 4, 0) - .8 * max(-2 - s.infl, 0) + 15 * duty - 6 * s.k_anar - 12 * after - .12 * s.short
    dc = (tc - s.conf) * .06
    if dc < 0: dc = dc * 2
    s.conf = cl(s.conf + dc + cl(s.shock_conf, -30, 30), 0, 100)

    # 银钱金钱有本价：东西贵了，洋货便宜，金银外流，市面变紧；东西贱了，金银流回来。纸币没有这根绳，本价跟着物价走
    if s.std == 3: s.par = s.price
    gap = cl(s.price / s.par - 1, -.5, .5)

    # 流动性：贷款在涨、信心足就活；坏账、集中、闲钱趴着就紧
    tl = 52 + 70 * s.cg + .3 * (s.conf - 58) - .8 * max(s.bad - 2, 0) * (1 - .8 * s.k_plan) - .4 * (s.top - 45) - 12 * s.idle * cl(.5 - cn, 0, 1) + 6 * ease + .3 * (20 - s.reserve) - 5 * s.k_leak - 10 * gap
    s.liq = cl(s.liq + (tl - s.liq) * .15 + cl(s.shock_liq, -25, 25), 0, 100)

    # 物价：活钱多就涨，利率长年压着也涨
    ti = .25 * (s.liq - 47) + 4 * max(ease, 0) - 20 * gap
    # 官定物价压着不让涨，压下去的都变成排队；没有中枢则各地各价，乱跳
    ti = ti * (1 - .85 * s.k_plan) * (1 - .4 * s.k_corp) + 12 * s.k_anar * noise
    s.infl = cl(s.infl + (ti - s.infl) * .08 + cl(s.shock_infl, -8, 8), -20, 60)
    s.price = cl(s.price + s.price * s.infl / 1200, 5, 100000)

    # 财富集中：牛市和清算都往上推，累进税往下拉
    tt = 45 + 10 * (s.heat - 1) + 12 * D - s.levy - 15 * s.k_plan - 12 * s.k_coop - 10 * s.k_com - 8 * s.k_anar
    if s.phase == 5: tt = tt + 15
    s.top = cl(s.top + (tt - s.top) * .01, 0, 100)

    # 产出：贷款在涨就旺；坏账断贷、市面无钱、利息太重、物价乱跳都伤产出
    to = 25 * s.cg + .08 * (s.conf - 57) - (.25 + .25 * D) * max(s.bad - 4, 0) - .12 * max(40 - s.liq, 0) - .4 * max(real - 9, 0) - .2 * max(s.infl - 4, 0)
    # 计划不怕坏账断贷，怕的是缺料停工；多压任务能多出一截
    to = to + s.k_plan * (.8 * (.25 + .25 * D) * max(s.bad - 4, 0) + .04 * (s.quota - 50) + 2 * s.drive)
    to = to * (.25 + .75 * D)
    # 放任的商人劲头足；合作社不肯扩招；官定价码养懒人；公社看民情；没有中枢处处不通；转轨头一年最难
    to = to + 6 * max(s.k_mkt - 1, 0) - .07 * s.short - 3 * s.k_coop - 1.2 * s.k_corp + .07 * s.k_com * (s.conf - 55) - 2 * s.k_anar - 5 * after
    to = cl(to, -20, 5 - 3 * s.k_coop)
    s.out = s.out + (to - s.out) * .25

    s.shock_heat = 0
    s.shock_conf = 0
    s.shock_liq = 0
    s.shock_infl = 0

    # 脆弱度：借钱炒的多、价离谱、坏账高。泡沫大了再加息，就是那根针。够了才会炸，随机只定落在哪个月
    s.pm = s.pm + 1
    s.frag = .5 * u + .6 * max(s.heat - 1.2, 0) / amp + .03 * s.bad + .1 * max(real - 8, 0) * u + .3 * (thin - 1)
    odds = cl((s.frag - .6) * .035, 0, .12) * s.k_mkt
    # 没有股市和私家银号，就没有挤兑可言
    run = 0
    if s.conf < 20 or s.bad > 20: run = own
    # 市面浅，涨一点只算兴旺，要涨得离谱才叫狂热
    hot = 1 + .55 * amp + .4 * (1 - D)
    cool = hot - .25 * amp
    new = s.phase
    if s.phase <= 3 and s.pm >= 3 and (spark < odds or run > .5): new = 4
    elif s.phase == 1 and s.conf > 55 and s.cg > 0: new = 2
    elif s.phase == 2 and s.heat > hot: new = 3
    elif s.phase == 2 and s.conf < 42: new = 6
    elif s.phase == 3 and s.heat < cool: new = 2
    elif s.phase == 4 and (s.pm >= 10 or s.pm >= 3 and s.heat <= 1): new = 5
    elif s.phase == 5 and (s.pm >= 24 or s.pm >= 6 and s.bad < 12): new = 6
    elif s.phase == 6 and s.pm >= 6 and s.conf > 45: new = 1
    if new != s.phase:
        s.pm = 0
        if new == 4:
            # 摔得多狠，全看摔之前堆得多高
            s.sev = cl(.5 * (s.heat - 1) + .4 * u + .02 * s.bad + .3 * s.credit / capc - .1, .1, 1)
            s.conf = max(s.conf - 8 - 22 * s.sev, 0)
        s.phase = new


def regime(s, luck):
    """路线适配：法律 → 系数，换制度 → 转轨。每月在 core() 之前跑一次，同样逐句译成脚本。

    luck ∈[-1,1]：年成与调度的运气，短缺不至于像钟摆一样准。
    干预经济是基准：各 k_* 取 1 或 0 时，core() 与没有路线适配时一模一样。传统、重农、禁工业也用基准，浅由金融深度管。
    """
    # 股市开度、可放款倍数、官定利率管不管用
    mkt = 1 + .2 * s.law_lf - .25 * s.law_corp
    cred = 1 + .15 * s.law_lf - .2 * s.law_leak
    if s.law_coop == 1: mkt = .1
    if s.law_coop == 1: cred = .4
    if s.law_com == 1: mkt = mkt * .5
    if s.law_com == 1: cred = cred * .7
    if s.law_anar == 1: mkt = mkt * .15
    if s.law_anar == 1: cred = cred * .4
    if s.law_cmd == 1: mkt = 0
    if s.law_cmd == 1: cred = 1
    tool = 1 - .4 * s.law_com
    if s.law_anar == 1: tool = 0

    # 换制度的当月：结旧账，定这一遭谁得谁失
    shut = max(s.g_mkt - mkt, 0)
    free = max(s.g_plan - s.law_cmd, 0)
    bind = max(s.law_cmd - s.g_plan, 0)
    lose = max(s.g_tool - tool, 0)
    share = max(s.law_coop - s.g_coop, 0) + max(s.law_com - s.g_com, 0)
    loose = max(mkt - s.g_mkt, 0)
    size = cl(.5 * shut + .5 * free + .4 * bind + .5 * lose + .3 * share + .1 * loose, 0, 1)
    s.changed = 0
    if size > .05:
        s.changed = 1
        s.t_size = max(size, s.t_size * s.trans / 36)
        s.trans = 36
        # 封市夺产：有产者失手，小储户陪葬，下层分到一点。赎买则富人少亏一半
        s.t_up = 0 - 1.2 * shut * (1 - .5 * s.comp) - .5 * share + 1 * free
        s.t_mid = 0 - .4 * shut - .3 * lose - .4 * free
        s.t_low = .3 * shut + .2 * share - .5 * lose - .8 * free
        s.conf = max(s.conf - 25 * size, 0)
        # 封市那天，炒股的贷款收不回来：作废则大半成坏账，赎买则朝廷替他们还掉一半
        gone = s.spec * cl(shut, 0, 1)
        s.spec = s.spec - gone
        s.bad = cl(s.bad + 40 * gone * (1 - .5 * s.comp) / max(s.credit + gone, 1), 0, 60)
        s.greed = s.greed * (1 - .7 * cl(shut, 0, 1))
        # 放开计划：压了多年的短缺一夜变成涨价，虚报的家底翻出来是烂账，内部人低价得手
        s.infl = cl(s.infl + free * .4 * s.short, -20, 60)
        s.bad = cl(s.bad + free * .3 * s.fake, 0, 60)
        s.top = cl(s.top + 8 * free - 8 * share - 6 * bind, 0, 100)
        s.short = s.short * (1 - .6 * free)
        s.drive = 0
    s.g_mkt = mkt
    s.g_cred = cred
    s.g_tool = tool
    s.g_plan = s.law_cmd
    s.g_coop = s.law_coop
    s.g_com = s.law_com

    # 系数三年走完；关市是一道命令的事，只要半年
    s.k_mkt = s.k_mkt + cl(mkt - s.k_mkt, -.17, .03)
    s.k_cred = s.k_cred + cl(cred - s.k_cred, -.03, .03)
    s.k_tool = s.k_tool + cl(tool - s.k_tool, -.1, .03)
    s.k_plan = s.k_plan + cl(s.law_cmd - s.k_plan, -.03, .03)
    s.k_coop = s.k_coop + cl(s.law_coop - s.k_coop, -.03, .03)
    s.k_com = s.k_com + cl(s.law_com - s.k_com, -.03, .03)
    s.k_anar = s.k_anar + cl(s.law_anar - s.k_anar, -.1, .05)
    s.k_corp = s.k_corp + cl(s.law_corp - s.k_corp, -.03, .03)
    s.k_leak = s.k_leak + cl(s.law_leak - s.k_leak, -.03, .03)
    s.trans = max(s.trans - 1, 0)

    # 计划下的毛病：要项目的胃口越养越大，短缺逼得收手，歇过来又上。产量往高里报
    brink = 40 + .4 * s.quota
    if s.short > brink: s.retreat = 1
    calm = brink - 20
    if s.short < calm: s.retreat = 0
    push = .025
    if s.retreat == 1: push = -.08
    s.drive = cl(s.drive + push * s.k_plan - .05 * (1 - s.k_plan), 0, 1)
    ts = s.k_plan * (.4 * s.quota + 35 * s.drive + .25 * s.fake + .4 * max(s.liq - 50, 0)) + 15 * s.k_com * (1 - s.k_plan) + 22 * s.k_anar + 12 * s.t_size * s.trans / 36 + 45 * luck * s.k_plan
    s.short = cl(s.short + (ts - s.short) * .06 + cl(s.shock_short, -15, 15), 0, 100)
    s.shock_short = 0
    honest = 1 - .22 * s.stat
    tf = (s.k_plan * (12 + .3 * s.quota + 20 * s.drive + .25 * s.short) + 20 * s.k_corp) * honest
    s.fake = cl(s.fake + (tf - s.fake) * .05, 0, 100)


def deputy(s, slip):
    """钱法属官：照方针定这个月动什么。只看得见奏报（s.r_*）。同样逐句译成脚本。

    结果是三个步子 sr ss sm（−1、0、1），由外面去按同一套按钮，代价也就同一套。slip ∈[0,1)，运气坏时办反。
    """
    crisis = 0
    if s.r_phase > 3: crisis = 1
    # 方针一 稳物价：眼里只有物价，股市疯不疯不归他管
    goal = 8 + 2 * (s.r_infl - .3) - 5 * crisis
    hold = 20 + 6 * (s.r_infl - .3) - 10 * crisis
    guard = 50
    if s.pol_money == 1 and crisis == 1: goal = goal - 2
    if s.pol_money == 2:
        # 方针二 保增长：钱要便宜、款要放得出去，出了事就放水
        goal = 5 - 2 * crisis + .8 * max(s.r_infl - 4, 0)
        hold = 10
        guard = 40
    elif s.pol_money == 3:
        # 方针三 防泡沫：见热就压，宁可市面冷清
        goal = 9 + 5 * max(s.r_heat - 1.1, 0) - 3 * crisis
        hold = 30
        guard = 80
    # 市面浅，经不起重手：票号钱庄的年头最多加到九厘，机构齐了才敢到一分三
    # 有选举的国家：选前要讨好人，选后才肯收拾
    goal = cl(goal - 1.5 * s.poll, 3, 8 + 5 * s.depth / 100)
    hold = cl(hold, 10, 40)

    # 利率隔月动一次，每次一厘。前一步还没传到市面，先等着看；出了事才顾不得等
    turn = s.tick % 2
    gap = goal - s.rate
    lag = s.rate - s.felt
    sr = 0
    if turn == 0 and gap >= 1 and lag < 1: sr = 1
    elif turn == 0 and gap <= -1 and (crisis == 1 or lag > -1): sr = -1
    # 准备金、保证金半年看一回
    turn = s.tick % 6
    gap = hold - s.reserve
    ss = 0
    if turn == 3 and gap >= 5: ss = 1
    elif turn == 3 and gap <= -5: ss = -1
    gap = guard - s.margin
    sm = 0
    if turn == 0 and gap >= 10: sm = 1
    elif turn == 0 and gap <= -10: sm = -1
    # 计划之下管的是投资定额：专管物价的求稳，保增长的压任务，防险的少铺摊子
    aim = 45
    if s.pol_money == 2: aim = 80
    if s.pol_money == 3: aim = 30
    if s.short > 65: aim = aim - 20
    turn = s.tick % 4
    gap = aim - s.quota
    sq = 0
    if turn == 1 and gap >= 10: sq = 1
    elif turn == 1 and gap <= -10: sq = -1
    # 十五件里有一件看反了文书
    if slip < .07: sr = 0 - sr
    return sr, ss, sm, sq


def livelihood(s):
    """谁得谁担：三层各加减多少生活水平（点）。同样逐句译成脚本。

    减产、停工、红利缩水由引擎自己算进工钱和利润，这里只补它不知道的：纸面物价、存款、股价地价、放债收息、贫富。
    """
    D = s.depth / 100
    dear = max(s.infl - 3, 0)
    cheap = max(-1 - s.infl, 0)
    gulf = s.top - 50
    # 下层：工钱追不上物价；东家裁人，散工先没饭吃；物价跌，租子和欠债却不减
    s.sol_low = cl(0 - .1 * dear - .03 * max(-2 - s.out, 0) - .03 * cheap - .015 * gulf - .02 * s.short + .4 * s.k_plan + .25 * s.k_coop + .3 * s.k_com + s.t_low * s.trans / 36, -2, 1)
    # 中层：积蓄放在钱庄，倒账便没了；物价涨，积蓄变薄；物价跌，领薪水的占点便宜
    s.sol_mid = cl(0 - .07 * dear - .06 * (.3 + .7 * D) * max(s.bad - 4, 0) * (1 - s.k_plan) + .04 * cheap - .015 * s.short + s.t_mid * s.trans / 36, -1.5, .3)
    # 上层：股票地产都在他们手里，身家高低是一层，眼下正涨正跌又是一层；放债的喜跌不喜涨；钱越集中越好过
    s.sol_up = cl(.7 * D * (s.heat - 1) + .5 * (1.2 - D) * (s.lheat - 1) + (4 + 6 * D) * s.mom + .04 * cheap - .03 * dear + .015 * gulf - .6 * s.k_plan - .5 * s.k_coop - .7 * s.k_com - .3 * s.k_anar + s.t_up * s.trans / 36, -1.5, 1.5)
    # 两年来官定利率、保证金变了多少。各家的脸色只看这个差，慢慢就习惯了；加了又减，等于没动，刷不出好感
    s.rate_slow = s.rate_slow + (s.rate - s.rate_slow) / 12
    s.margin_slow = s.margin_slow + (s.margin - s.margin_slow) / 12
    s.mood_rate = cl(s.rate - s.rate_slow, -4, 4)
    s.mood_margin = cl((s.margin - s.margin_slow) / 10, -3, 3)


# ---- 政策 ----
def laissez(s, m): pass


def early(s, m):
    """看见热度过线就一路加到 11，炸了立刻降到 3，平时 8"""
    t = 3 if s.phase > 3 else 11 if s.heat > 1.3 else 8
    s.rate += (t > s.rate) - (t < s.rate)


def tight(s, m): s.rate = 13


def easy(s, m): s.rate = 3


def rescue(s, m):
    if s.phase == 4 and s.pm == 1: s.shock_conf += 25; s.shock_liq += 15; s.shock_heat += .15; s.moral = cl(s.moral + 25, 0, 100)


def margin(s, m): s.margin, s.reserve = 90, 35


def press(s, sr, ss, sm, sq):
    """按钮与其代价，同 hb_act_*"""
    if s.law_cmd:
        s.quota = cl(s.quota + 10 * sq, 10, 90)
        if sq: s.shock_short += 3
        return
    if sr: s.rate = cl(s.rate + sr, 1, 20); s.shock_conf += -1.5 if sr > 0 else .5
    if ss and s.depth > 30: s.reserve = cl(s.reserve + 5 * ss, 5, 50); s.shock_liq += -4 if ss > 0 else 3
    if sm and s.depth > 50:
        s.margin = cl(s.margin + 10 * sm, 10, 100)
        s.shock_heat -= cl(s.spec * .003, .01, .1) if sm > 0 else -.02
        if sm > 0: s.shock_conf -= 1.5


def deputed(pol):
    def f(s, m):
        r = s.rep[0]; s.tick = m + 1; s.pol_money = pol or court(s, r)
        s.r_infl, s.r_heat, s.r_phase, s.r_spec = r['infl'] * .5, r['heat'], r['phase'], r['spec'] * .55
        press(s, *deputy(s, s.dice.random()))
    return f


def court(s, r):
    """AI 朝廷：疼过就防泡沫，涨价凶就稳物价，日子久了又只想着增长"""
    s.scar = 96 if r['phase'] == 4 else max(getattr(s, 'scar', 0) - 1, 0)
    return 1 if abs(r['infl'] * .5) > 3 and r['phase'] < 4 else 3 if s.scar > 0 and r['phase'] < 4 else 2


def late(s, m):
    """泡沫吹大了才猛加息"""
    t = 3 if s.phase > 3 else 14 if s.heat > 1.9 else 8
    s.rate += (t > s.rate) - (t < s.rate)


POL = {"晚加息": late, "放任": laissez, "早加息": early, "救市": rescue, "早加息+救市": lambda s, m: (early(s, m), rescue(s, m)), "常年高息": tight, "常年低息": easy, "严管杠杆": margin, "委派·稳物价": deputed(1), "委派·保增长": deputed(2), "委派·防泡沫": deputed(3), "自动驾驶": deputed(0)}


def depth_at(m):
    y = 1836 + m / 12
    return 20 + (20 if y > 1855 else 0) + (25 if y > 1872 else 0) + (15 if y > 1885 else 0) + (15 if y > 1905 else 0)


def run(pol, seed, years=100, trace=False, idle=.3):
    r = random.Random(seed); s = S(); s.dice = random.Random(seed + 999); hist = []; s.rep = [dict(infl=0, heat=1, phase=1, spec=0)] * 3; crises = []; cur = None
    for m in range(years * 12):
        s.depth += cl(depth_at(m) - s.depth, -.5, .5); s.moral = max(s.moral - .4, 0)
        s.idle = idle; s.lheat += (1 + .6 * (s.heat - 1) - s.lheat) * .1  # 地价在真脚本里归市场模块，这里只求大样
        POL[pol](s, m)
        a = s.phase; regime(s, s.dice.uniform(-1, 1)); core(s, r.uniform(-1, 1), r.random()); livelihood(s)
        s.rep = s.rep[1:] + [dict(infl=s.infl, heat=s.heat, phase=s.phase, spec=s.spec)]
        if s.phase == 4 and a != 4: cur = dict(m=m, sev=s.sev, peak=s.heat, spec=s.spec, credit=s.credit, low=0, rec=None); crises.append(cur)
        if cur:
            if m - cur['m'] < 48 and s.out < cur['low']: cur['low'] = s.out
            if cur['rec'] is None and s.phase in (1, 2, 6) and s.out > cur['low'] / 3: cur['rec'] = m - cur['m']
        hist.append((m, s.phase, s.rate, s.credit, s.spec, s.bad, s.liq, s.heat, s.infl, s.conf, s.top, s.out, s.price, cl(.4 * (s.conf - 57) + 1.5 * (8 - s.felt), -30, 15), s.sol_low, s.sol_mid, s.sol_up))
        if trace and m % 3 == 0: print(f"{1836 + m // 12}.{m % 12 + 1:<2} 阶段{s.phase} 息{s.rate:2} 信用{s.credit:5.1f} 炒{s.spec:5.1f} 坏{s.bad:4.1f} 活{s.liq:4.0f} 热{s.heat:4.2f} 胀{s.infl:5.1f} 信{s.conf:4.0f} 集{s.top:3.0f} 产{s.out:5.1f} 脆{s.frag:4.2f}")
    return hist, crises


def check(log):
    """实机日志逐月核对：拿当月输入（HBI 行）喂给 core()，与当月结果（HB 行）比"""
    f = lambda line: {k: float(v.replace(",", "")) for k, v in re.findall(r"(\w+)=(-?[\d.,]+)", line)}
    text = [l for l in open(log, encoding="utf-8-sig", errors="replace") if "ERROR" not in l]; last = {}; route = {}; worst = {}; n = 0
    for l in text:
        if "HBJ|" in l: route[l.split("|")[2]] = f(l)
        elif "HBI|" in l or "HX|" in l: last[l.split("|")[2]] = {**f(l), **route.pop(l.split("|")[2], {})}
        elif "HB|" in l and "phase=" in l and "heat=" in l and l.split("|")[2] in last:
            x, y = last.pop(l.split("|")[2]), f(l); s = S(); s.__dict__.update({k: v for k, v in x.items() if k[:2] != "d_"})
            if "d_luck" in x: regime(s, x["d_luck"])
            core(s, x["d_noise"], x["d_spark"]); n += 1
            for k in "felt credit spec bad liq heat infl conf phase top out frag price".split():
                d = abs(getattr(s, k) - y[k])
                if d > worst.get(k, (-1,))[0]: worst[k] = (d, l.split("|")[1], round(getattr(s, k), 3), y[k])
    print(f"核对 {n} 个月，各项最大差（日志截到两位小数，约 0.01 以内即一致）")
    for k, v in worst.items(): print(f"  {k:7} 差 {v[0]:.4f}  {v[1]}  双胞胎 {v[2]}  脚本 {v[3]}")


def strata(seeds):
    """四种局面下三层各得失多少（生活水平点数；不含引擎自己算的工钱红利）"""
    H = [x for p in ("放任", "常年低息", "委派·稳物价", "委派·保增长", "委派·防泡沫") for sd in range(seeds) for x in run(p, sd)[0]]
    kinds = {"繁荣（狂热期，物价稳）": lambda x: x[1] == 3 and -1 < x[8] < 3, "恐慌清算": lambda x: x[1] in (4, 5), "通胀而又狂热（年涨五厘以上）": lambda x: x[8] > 5 and x[1] == 3, "只有通胀，没有狂热": lambda x: x[8] > 4 and x[7] < 1.25 and x[1] < 4, "通缩（年跌三厘以上，已过清算）": lambda x: x[8] < -3 and x[1] in (1, 2, 6)}
    for era, a, b in (("1836–1860 金融浅", 0, 288), ("1890 以后 金融深", 648, 9999)):
        print(era + "        下层   中层   上层   （最差一成／最好一成）")
        for k, f in kinds.items():
            v = [x for x in H if a <= x[0] < b and f(x)]
            if len(v) < 50: print(f"  {k}：样本太少（{len(v)} 个月）"); continue
            z = [sorted(x[i] for x in v) for i in (14, 15, 16)]
            print(f"  {k}：" + "  ".join(f"{st.mean(c):+.2f}" for c in z) + "   " + "  ".join(f"{c[len(c) // 10]:+.2f}/{c[-len(c) // 10]:+.2f}" for c in z) + f"   {len(v)} 个月")


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seeds", type=int, default=40); a.add_argument("--policy", nargs="*", default=list(POL)); a.add_argument("--strata", action="store_true", help="四种局面下三层的得失"); a.add_argument("--check", help="debug.log 路径"); a.add_argument("--idle", type=float, default=.3); a.add_argument("--trace", type=int); o = a.parse_args()
    if o.strata: strata(o.seeds); return
    if o.check: check(o.check); return
    if o.trace is not None: run(o.policy[0], o.trace, trace=True, idle=o.idle); return
    for p in o.policy:
        gaps, lows, late, recs, cnt, outs, tops, pr, vol, H = ([] for _ in range(10))
        for sd in range(o.seeds):
            h, c = run(p, sd, idle=o.idle); H += h; cnt.append(len(c)); outs.append(st.mean(x[11] for x in h)); tops.append(h[-1][10]); pr.append(h[-1][12]); vol.append(st.pstdev(x[11] for x in h))
            gaps += [(y['m'] - x['m']) / 12 for x, y in zip(c, c[1:])]; lows += [x['low'] for x in c if x['m'] < 288]; late += [x['low'] for x in c if x['m'] > 480]; recs += [x['rec'] for x in c if x['rec']]
        q = lambda v, k: sorted(v)[int(k * (len(v) - 1))] if v else float('nan')
        print(f"\n【{p}】每百年危机 {st.mean(cnt):.1f} 次；间隔 10/50/90 分位 {q(gaps,.1):.1f}/{q(gaps,.5):.1f}/{q(gaps,.9):.1f} 年；谷底产出 早期 {q(lows,.5):.1f} 后期中位 {q(late,.5):.1f} 最狠一成 {q(late,.1):.1f} 最狠 {q(late,0):.1f}；恢复 {q(recs,.5)} 个月（九成内 {q(recs,.9)}）\n  产出均值 {st.mean(outs):+.2f} 波动 {st.mean(vol):.2f}；末年集中 {st.mean(tops):.0f} 物价 {st.median(pr):.0f}；太平年月产出 {st.mean(x[11] for x in H if x[1] < 4):+.2f} 盖厂劲头 {st.mean(x[13] for x in H):+.1f}% 贷款余额 {st.mean(x[3] for x in H):.0f}；物价年变动幅度 {st.mean(abs(x[8]) for x in H):.1f}%；乱世占 {sum(x[1] > 3 for x in H) / len(H):.0%}")
        print("  范围 5%/50%/95%：" + "  ".join(f"{n} {q([x[i] for x in H],.05):.1f}/{q([x[i] for x in H],.5):.1f}/{q([x[i] for x in H],.95):.1f}" for n, i in dict(信用=3, 炒作=4, 坏账=5, 流动=6, 热度=7, 通胀=8, 信心=9).items()))


if __name__ == "__main__": main()
