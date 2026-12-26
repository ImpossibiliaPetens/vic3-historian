"""户部【天下】的 Python 双胞胎：列强盛衰、银价、汇率。方程与 mod/hubu/common/scripted_effects/hb_world.txt 一一对应，调参先在这里跑。

用法：python -X utf8 tools/hubu_world_sim.py [种子] [--plot 图.png] [--stats]
真实 GDP 由假想的增长率、噪声、战争代替；游戏里读真值。
"""
import random, sys

clamp = lambda x, a, b: max(a, min(b, x))
START = {  # 名：GDP（百万镑）、趋势增长、识字率、本位、恐慌前的家底
    "GBR": (28, 3.0, .55, 2), "FRA": (23, 2.2, .45, 1), "USA": (18, 5.0, .65, 1), "PRU": (10, 4.0, .70, 1), "RUS": (23, 2.0, .10, 1),
    "AUS": (10, 2.0, .35, 1), "SPA": (6.6, 1.5, .20, 1), "TUR": (10, 1.0, .05, 1), "NET": (2.4, 2.0, .60, 1), "SWE": (2.3, 2.8, .70, 1),
    "BRZ": (4.1, 2.0, .10, 1), "SAR": (4.3, 2.5, .25, 1)}
CHI = 87
CLEAR = (6, 14)  # 清算期月数 ＝ 前 ＋ 后 × 烈度
HEAL = (.3, 12, 12)  # 萧条满一年后，坏账清完、价钱便宜，信心每月自己抬 0.3，最多 12


class C:
    def __init__(s, n, a, r):
        s.n, s.gdp, s.trend, s.lit, s.std = n, *a
        s.r = r; s.gl = s.gdp; s.g = s.tr = 3.; s.war = 0; s.noise = 0.; s.debt = 20.; s.tb = 0.
        s.D = .55 + .5 * s.lit; s.pool = 1.5 + 3 * s.lit
        s.rate = 5 + 3 * (1.3 - s.D); s.lev = 8 + 22 * s.lit; s.heat = 1.; s.fund = s.stock = 100.; s.conf = 60.
        s.infl = 1.; s.fx = 100.; s.par = s.ppp = 100.; s.last = s.std; s.stress = 0.; s.phase = 1; s.t = 0; s.sev = 0.; s.panics = []; s.will = 0.; s.tbn = s.tb; s.light()

    def light(s):  # 导火索：险情 haz 逐月积累，烧到 fuse 便恐慌
        s.haz = 0.; s.fuse = s.r.choices((.25, .5, .8, 1.1, 1.5, 2), (15, 20, 20, 20, 15, 10))[0]

    def real(s, y):  # 游戏外的替身
        r = s.r
        if s.war: s.war -= 1; s.debt = min(95, s.debt + 1.2)
        else:
            s.debt = max(10, s.debt - .25)
            if r.random() < .005: s.war = r.randint(8, 30)
        s.noise = .9 * s.noise + r.gauss(0, .9)
        g = s.trend + s.noise - 2.5 * (s.war > 0) + (2 if s.phase in (2, 3) else -4 * (1 + s.sev) if s.phase in (4, 5) else 0)
        s.gdp *= 1 + g / 1200; s.tb = .97 * s.tb + r.gauss(0, .15) + .004 * (s.ppp / s.fx - 1) * 100
        s.D = clamp(.55 + .5 * s.lit + .15 * ((y > 1840) + (y > 1850) + (y > 1870) + (y > 1890)) * min(1, s.lit * 2), .5, 1.6)
        s.lit = min(.95, s.lit + .0004)

    def month(s, w, all_):
        gm = clamp((s.gdp / s.gl - 1) * 1200 + s.r.gauss(0, 15), -30, 30); s.gl = s.gdp
        s.g += .05 * (gm - s.g); s.tr += .02 * (s.g - s.tr); gx = clamp(s.g - s.tr, -8, 8)
        D, war = s.D, s.war > 0; rn = 5 + .5 * s.infl; easy = clamp(rn - s.rate, -8, 6); boom = s.phase <= 3; s.t += 1
        # 本位更换：以当时汇率为平价
        if s.last != s.std:
            s.par = s.fx if s.std == 2 else s.fx * 100 / w["silver"]; s.last = s.std; s.stress = 0
        # 汇率压力，月 %
        tb = clamp(s.tb, -10, 10); s.tbn += .03 * (tb - s.tbn)
        pr = clamp(.15 * clamp(tb - s.tbn, -6, 6) + .02 * tb + .10 * (s.rate - s.infl - w["rate"] + w["infl"]) + .03 * (s.conf - w["conf"]) - .04 * max(0, s.debt - 50) * war, -4, 3)
        old = s.fx
        if s.std == 2: s.fx += .25 * (s.par - s.fx); s.stress = clamp(s.stress * .94 - 6 * pr, 0, 100)
        elif s.std == 1: s.fx += .35 * (s.par * w["silver"] / 100 * (1 + pr / 100) - s.fx); s.stress = clamp(s.stress * .94 - 4 * pr, 0, 100)
        else: s.stress = 0; s.fx *= 1 + (pr + .8 * (s.ppp / s.fx - 1) * 4) / 100
        s.fx = clamp(s.fx, 5, 300); dfx = (s.fx / old - 1) * 100
        s.ppp = clamp(s.ppp * (1 - (s.infl - w["infl"]) / 1200) + .01 * (s.fx - s.ppp), 5, 300)
        # 杠杆与热度
        if boom:
            s.lev += D * (.30 * (s.heat - .85) + .045 * easy + .010 * (s.conf - 52)) - .006 * s.lev
            s.heat += D * (.005 * easy + .0007 * (s.conf - 52) + .0010 * min(8, s.pool)) + .030 * max(0, s.heat - 1) - .045 * max(0, s.heat - 1) ** 2 + .05 * max(0, 1 - s.heat) - .0006 * max(0, s.lev - 35)
        elif s.phase == 4: s.heat -= .10 * s.sev + .02; s.lev *= .97
        elif s.phase == 5: s.heat += .06 * (.75 - s.heat); s.lev *= .965
        else: s.heat += .05 * (.95 - s.heat); s.lev *= .985
        s.lev = clamp(s.lev, 0, 100); s.heat = clamp(s.heat, .3, 4)
        # 信心
        ct = 56 + 1.3 * gx + 12 * (s.heat - 1) - 6 * war - .25 * max(0, s.debt - 40) - .4 * max(0, s.lev - 35) - .1 * s.stress - (30 if s.phase == 4 else 14 if s.phase == 5 else 0) + (min(HEAL[1], HEAL[0] * max(0, s.t - HEAL[2])) if s.phase == 6 else 0)
        s.conf = clamp(s.conf + .09 * (ct - s.conf), 0, 100)
        # 物价
        it = .8 + .06 * (s.conf - 55) + 2.5 * (s.heat - 1) + war * (7 if s.std == 3 else 2) - (4 if s.phase in (4, 5) else 1.5 if s.phase == 6 else 0) - .4 * clamp(dfx, -4, 4) * 3
        s.infl = clamp(s.infl + .07 * (it - s.infl), -15, 40)
        # 大盘
        s.fund = clamp(s.fund * (1 + clamp(.5 + .5 * s.g + .3 * s.infl - (6 if s.phase in (4, 5) else 0), -20, 15) / 1200), 5, 2000); s.stock = s.fund * s.heat
        # 利率：半年会议似的，慢半拍；恐慌时想降，黄金外流时降不下去
        rt = 4.2 + .5 * s.infl + 3.5 * (s.heat - 1) + .05 * max(0, s.lev - 20) + 3 * max(0, 1.2 - D) + .05 * s.stress - (3 if s.phase >= 4 else 0)
        rt = clamp(rt, 1, 20)
        if abs(rt - s.rate) > .5: s.rate += .25 if rt > s.rate else -.25
        # 阶段
        if boom:
            s.haz += .0011 * max(0, s.lev - 18) * (.4 + 2 * max(0, s.heat - 1)) * (1 + .25 * max(0, s.rate - rn)) + (.0010 * s.lev if s.conf < 36 else 0)
            if s.haz >= s.fuse and s.lev > 15: s.panic(w, all_)
            elif s.heat > 1.45 or s.lev > 36: s.phase = 3
            elif s.heat > 1.05 and s.conf > 54: s.phase = 2
            else: s.phase = 1
        elif s.phase == 4 and s.t >= 4: s.phase, s.t = 5, 0
        elif s.phase == 5 and (s.t >= CLEAR[0] + CLEAR[1] * s.sev): s.phase, s.t = 6, 0
        elif s.phase == 6 and s.t >= 8 and s.conf > 47: s.phase, s.t = 1, 0; s.light()
        # 本位选择
        gold = w["gold"]; s.will = clamp(s.will + (.03 * (gold - 28) + .06 * (92 - w["silver"]) + 2 * (D - .92)) if s.std == 1 else s.will, 0, 100)
        if s.std == 1 and s.will >= 100 and s.stress < 20 and not war and boom: s.std = 2; s.will = 0
        elif s.std < 3 and war and s.debt > 65 and s.stress > 25: s.std = 3; s.back = w["y"]
        elif s.std == 2 and s.stress > 80 and not boom: s.std = 3
        elif s.std == 3 and not war and s.debt < 60 and s.conf > 52 and s.infl < 5 and s.r.random() < .02: s.std = 2 if gold > 45 else 1

    def panic(s, w, all_):
        s.sev = clamp((s.lev - 14) / 40 + .25 * (s.heat - 1), .15, 1); s.panics.append((w["y"], round(s.sev, 2))); s.phase, s.t = 4, 0
        s.conf = max(0, s.conf - 8 - 22 * s.sev); s.heat *= 1 - .3 * s.sev
        cut = 1  # 相救：不受黄金掣肘的央行出手，跌得浅，但旧债留着
        if s.D > 1 and s.stress < 30: s.sev *= .7
        else: s.lev *= .9
        w["last"] = s.n
        for o in all_:
            if o is not s:
                link = clamp(.1 + 1.6 * s.gdp / w["gdp"] + .15, 0, 1)  # 末项代两国贸易
                o.conf = max(0, o.conf - 18 * s.sev * link); o.heat = max(.3, o.heat - .2 * s.sev * link); o.haz += .5 * s.sev * link * (o.phase <= 3)


def world(cs, w, y):
    tot = sum(c.gdp for c in cs); w.update(y=y, gdp=tot)
    for k in ("conf", "rate", "infl", "heat"): w[k] = sum(getattr(c, k) * c.gdp for c in cs) / tot
    chi = w["chi"] = w["chi"] * (1 + 1.2 / 1200)
    w["gold"] = 100 * sum(c.gdp for c in cs if c.std == 2) / tot; chi *= .5  # 跑全套的国家不在均值里，用银只算一半
    sil = 100 * (sum(c.gdp for c in cs if c.std == 1) + chi) / (tot + chi)
    w["mine"] += .008 * sum(c.gdp * ((y > 1865) + (y > 1880)) for c in cs if c.lit > .3) / tot + .002  # 矿山技术普及，产银渐多
    tgt = clamp(100 + .75 * (sil - w["sil0"]) - w["mine"], 20, 150); w["silver"] += .02 * (tgt - w["silver"])


def main(seed=1):
    r = random.Random(seed); cs = [C(n, a, random.Random(seed * 100 + i)) for i, (n, a) in enumerate(START.items())]
    tot = sum(c.gdp for c in cs); w = dict(silver=100., mine=0., chi=CHI, last=None, sil0=100 * (tot + CHI / 2 - 28) / (tot + CHI / 2)); hist = []
    for m in range(1200):
        y = round(1836 + m / 12, 2); world(cs, w, y)
        for c in cs: c.real(y); c.month(w, cs)
        hist.append((y, w["silver"], w["gold"], w["conf"], [(c.stock, c.heat, c.conf, c.rate, c.infl, c.fx, c.std, c.lev, c.phase) for c in cs]))
    return cs, w, hist


def stats(n):
    """多种子：两次恐慌相隔几年、各国是否同拍、金本位何时过半。"""
    import statistics as st
    gaps, per, cor, turn, low = [], [], [], [], []
    for k in range(n):
        cs, w, h = main(k)
        for c in cs: gaps += [b[0] - a[0] for a, b in zip(c.panics, c.panics[1:])]; per.append(len(c.panics))
        big = [[x[4][j][1] for x in h] for j in range(6)]
        cor += [st.correlation(big[a], big[b]) for a in range(6) for b in range(a)]
        turn.append(next((x[0] for x in h if x[2] > 50), 9999)); low.append(h[-1][1])
    q = lambda v: " ".join(f"{x:.2f}" for x in (min(v), *st.quantiles(v, n=4), max(v)))
    print("相隔年数", q(gaps), "\n每国百年次数", q(per), "\n六强热度两两相关", q(cor), "\n金本位过半之年", q(turn), "\n1936 银价", q(low))


if __name__ == "__main__" and "--stats" in sys.argv: stats(30)
elif __name__ == "__main__":
    cs, w, h = main(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1)
    print("年   ", "银价 金本位% 世界信心", *(f"{c.n:>16}" for c in cs[:6]))
    for x in h[::60]: print(x[0], f"{x[1]:5.0f} {x[2]:5.0f} {x[3]:5.0f}  ", *(f"{i[0]:4.0f} h{i[1]:.1f} L{i[7]:.0f} s{i[6]}" .rjust(16) for i in x[4][:6]))
    for j, c in enumerate(cs):
        f = lambda k: (min(x[4][j][k] for x in h), max(x[4][j][k] for x in h))
        print(c.n, len(c.panics), "次：", " ".join(f"{int(a)}({b})" for a, b in c.panics), "| 热 %.1f-%.1f 信 %.0f-%.0f 利 %.1f-%.1f 胀 %.0f~%.0f 汇 %.0f-%.0f" % (*f(1), *f(2), *f(3), *f(4), *f(5)))
    if "--plot" in sys.argv:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(3, 1, figsize=(14, 11), sharex=True); X = [x[0] for x in h]
        for j, c in enumerate(cs[:6]):
            ax[0].plot(X, [x[4][j][1] for x in h], label=c.n); ax[1].plot(X, [x[4][j][2] for x in h]); ax[2].plot(X, [x[4][j][5] for x in h])
        ax[2].plot(X, [x[1] for x in h], "k--"); ax[0].legend(ncol=6); fig.savefig(sys.argv[sys.argv.index("--plot") + 1], dpi=70)
