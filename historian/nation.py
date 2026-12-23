"""国势：发展指标、仿 HDI 指数、百分制评分、GDP 增长率。只算数，不涉及 AI。"""
from __future__ import annotations

import json
import math

from . import paths
from .events import _ev
from .ideology import curve

ITEMS = ["规模", "富裕", "教育", "健康", "就业", "公平", "工业化", "城市化", "科技", "治理"]


def config() -> dict:
    return json.loads((paths.CONFIG_DIR / "scoring.json").read_text(encoding="utf-8"))


# ---------- GDP 增长率 ----------
def growth(h: dict) -> dict:
    """{"years": [[1836, 0.124], …], "halves": [[1892, 0, -0.076], …], "ytd": 本年至今, "yoy": 比去年同日}"""
    lv = {(y, i): g for y, i, g, *_ in h["levels"]}
    years = [[y, round(lv[(y + 1, 0)] / g - 1, 4)] for (y, i), g in lv.items() if i == 0 and (y + 1, 0) in lv]
    halves = []
    for (y, i), g in lv.items():
        nxt = lv.get((y, 1) if i == 0 else (y + 1, 0))
        if nxt:
            halves.append([y, i, round(nxt / g - 1, 4)])
    first = max((y for y, i in lv if i == 0), default=None)
    ytd = round(h["gdp"] / lv[(first, 0)] - 1, 4) if first and h["gdp"] else None
    return {"years": years, "halves": halves, "ytd": ytd, "ytd_year": first, "yoy": h["yoy"]}


def average(years: list, n=10) -> float | None:
    v = [r for _, r in years[-n:]]
    return math.prod(1 + r for r in v) ** (1 / len(v)) - 1 if v else None


# ---------- 发展指数 ----------
def hdi(sol, literacy, gdp_pc, cfg) -> dict | None:
    if not (sol and literacy and gdp_pc):
        return None

    def norm(x, lo, hi):
        return max(0.01, min(1.0, (x - lo) / (hi - lo)))
    (a, b), (c, d) = cfg["hdi"]["sol"], cfg["hdi"]["gdp_pc"]
    h, e, i = norm(sol, a, b), max(0.01, min(1.0, literacy)), norm(math.log(gdp_pc), math.log(c), math.log(d))
    v = round((h * e * i) ** (1 / 3), 3)
    return {"value": v, "健康": round(h, 3), "教育": round(e, 3), "收入": round(i, 3)}


def hdi_history(h: dict, cfg) -> list:
    out = []
    for y, i, g, p, sol, lit in h["levels"]:
        if i == 0 and p:
            r = hdi(sol, lit, g / p, cfg)
            if r:
                out.append([y, r["value"]])
    return out


# ---------- 评分 ----------
def assess(s: dict) -> dict | None:
    world, pid = s.get("world") or {}, str(s["player"]["id"])
    me = world.get(pid)
    if not me:
        return None
    cfg, st = config(), s["stats"]
    cv = lambda k, x: curve(cfg["curves"][k], x)  # noqa: E731
    for c in world.values():
        c.setdefault("hdi", (hdi(c["sol"], c["literacy"], c["gdp_pc"], cfg) or {}).get("value"))

    def rank(k, low=False):
        vals = [c[k] for c in world.values() if c.get(k) is not None]
        if me.get(k) is None:
            return len(vals) + 1, len(vals) + 1
        return 1 + sum((v < me[k]) if low else (v > me[k]) for v in vals), len(vals)

    def stand(k):
        r, n = rank(k)
        return 100 * (n - r) / (n - 1) if n > 1 else 50
    n = len(world)

    lit10, sol10 = me.get("literacy_10y"), me.get("sol_10y")
    edu = stand("literacy")
    if lit10 is not None:  # 名次六成，进步四成；已近普及者无从再进，以高识字率替代进步
        edu = .6 * edu + .4 * max(cv("literacy_10y", me["literacy"] - lit10), cv("literacy_high", me["literacy"]))
    health = .75 * stand("sol") + .25 * stand("food")
    if sol10 is not None:
        health = .6 * health + .4 * cv("sol_10y", me["sol"] - sol10)
    hot = [m for m in s["movements"].values() if m["radicalism"] >= .5]
    violent = any(d.startswith("decree_violent_suppression") for d in s["decrees"])
    order = max(0, 100 - 50 * bool(s["civil_wars"]) - 12 * min(4, len(hot)) - 20 * violent - 10 * bool(s["suppressing"]))
    gov = .35 * cv("radicals", me["radicals"]) + .25 * cv("loyalists", me["loyalists"]) + .2 * order + .2 * cv("waste", me["waste"])
    gr = me["growth"]
    size = stand("gdp") if gr is None else .5 * stand("gdp") + .5 * cv("growth", gr)
    gini = me["gini"]

    raw = {"规模": size, "富裕": stand("gdp_pc"), "教育": edu, "健康": health, "就业": cv("unemployment", me["unemployment"]),
           "公平": cv("gini", gini) if gini is not None else 50, "工业化": stand("industry"), "城市化": stand("urban"), "科技": stand("tech"), "治理": gov}
    keys = {"规模": ("gdp", 0), "富裕": ("gdp_pc", 0), "教育": ("literacy", 0), "健康": ("sol", 0), "就业": ("unemployment", 1), "公平": ("gini", 1),
            "工业化": ("industry", 0), "城市化": ("urban", 0), "科技": ("tech", 0), "治理": ("radicals", 1)}
    pct = lambda x: f"{x:.1%}"  # noqa: E731
    value = {"规模": money(me["gdp"]), "富裕": f"人均 {me['gdp_pc']:.2f} 镑", "教育": f"识字率 {pct(me['literacy'])}", "健康": f"生活水准 {me['sol']:.1f}",
             "就业": f"失业率 {pct(me['unemployment'])}", "公平": f"基尼系数 {gini:.2f}" if gini is not None else "无数据", "工业化": f"工矿就业 {pct(me['industry'])}",
             "城市化": f"城镇人口 {pct(me['urban'])}", "科技": f"已得 {me['tech']} 项", "治理": f"激进派 {pct(me['radicals'])}"}
    ten = lambda now, old, f: "" if old is None else f"，十年前为 {f(old)}"  # noqa: E731
    basis = {
        "规模": "GDP 名次占一半，近一年增长率占一半" + (f"（{gr:+.1%}，达 5% 得满分）" if gr is not None else ""),
        "富裕": "人均 GDP 在各国中的名次",
        "教育": f"识字率名次占六成，十年进步占四成{ten(0, lit10, pct)}",
        "健康": f"游戏无寿命数据，以生活水准与粮食保障（{me['food']:.0%}）代之；十年进步占四成{ten(0, sol10, lambda x: f'{x:.1f}')}",
        "就业": f"无业 {st['unemployed'] / 1e4:,.0f} 万人，除以全部劳动力（含自耕农）",
        "公平": "由各人口组的人均收入算出，0 为人人均等，1 为一人独占",
        "工业化": "在制造业、矿业、电力、建筑业做工的人占全部在业者的比例",
        "城市化": "以工业、城市服务、官署军营为生的人口占比，是近似值",
        "科技": "已掌握科技的数量在各国中的名次",
        "治理": f"激进派 {pct(me['radicals'])}（35%），效忠派 {pct(me['loyalists'])}（25%），秩序 {order}（20%），税收流失 {pct(me['waste'])}（20%）"
              + (f"；有 {len(hot)} 场激进运动" if hot else "") + ("；正有内战" if s["civil_wars"] else ""),
    }
    w = cfg["weights"]
    total_w = sum(w[k] for k in ITEMS) or 1
    items = {}
    for k in ITEMS:
        r, m = rank(*keys[k])
        mx = 100 * w[k] / total_w
        items[k] = {"score": round(mx * max(0, min(100, raw[k])) / 100, 2), "max": round(mx, 1), "value": value[k], "rank": r, "of": m, "basis": basis[k]}
    total = round(sum(i["score"] for i in items.values()), 1)
    idx = hdi(me["sol"], me["literacy"], me["gdp_pc"], cfg)
    if idx:
        r, m = rank("hdi")
        idx.update(rank=r, of=m, tier=["前列", "中上", "中下", "后列"][min(3, 4 * (r - 1) // m)])
    rivals = [{k: c[k] for k in ("name", "gdp", "gdp_pc", "literacy", "sol", "unemployment", "gini", "industry", "urban", "tech", "radicals", "hdi")}
              for i, c in sorted(world.items(), key=lambda x: -x[1]["prestige"]) if i != pid][:3]
    return {"date": s["date"], "total": total, "grade": next(g for t, g in cfg["grades"] if total >= t), "items": items, "hdi": idx, "countries": n,
            "prestige_rank": rank("prestige")[0], "rivals": rivals, "gdp": me["gdp"], "sol": me["sol"], "yoy": gr,
            "per100": {"识字": round(100 * me["literacy"]), "激进派": round(100 * me["radicals"]), "效忠派": round(100 * me["loyalists"]),
                       "有选举权": round(100 * st["voters"] / max(1, st["pop"]))}}


def money(x) -> str:
    return f"{x / 1e8:,.2f} 亿镑" if x >= 1e8 else f"{x / 1e4:,.0f} 万镑"


def changes(old: dict | None, new: dict) -> list[tuple[str, float]]:
    """与上次相比，得失超过半分的各项，按幅度排列。"""
    if not old:
        return []
    d = [(k, round(new["items"][k]["score"] - old["items"][k]["score"], 1)) for k in ITEMS if k in old["items"]]
    return sorted((x for x in d if abs(x[1]) >= .5), key=lambda x: -abs(x[1]))


def changes_text(old, new, limit=3) -> str:
    return "，".join(f"{k} {v:+.1f}" for k, v in changes(old, new)[:limit])


def news(old: dict | None, new: dict | None, s: dict, since: str | None, marks: dict | None = None) -> list[dict]:
    """国势方面值得记下的变化。marks 记着上次宣布的等第与民生高点。"""
    if not new:
        return []
    marks = {} if marks is None else marks
    d, out = s["date"], []
    if not old:
        marks.update(grade=[d, new["grade"], new["total"], {k: v["score"] for k, v in new["items"].items()}], welfare=[d, new["gdp"], new["sol"]])
        return []
    floors = config()["grades"]
    order = [g for _, g in floors]
    m = marks.setdefault("grade", [old["date"], old["grade"], old["total"], {k: v["score"] for k, v in old["items"].items()}])
    if m[1] != new["grade"]:
        up = order.index(new["grade"]) < order.index(m[1])
        i = order.index(new["grade"])
        edge = floors[i][0] if up else floors[i - 1][0]
        if abs(new["total"] - edge) >= .8:  # 越过界线稍远才算数，免得在边上来回升降
            was = {"items": {k: {"score": v} for k, v in m[3].items()}}
            out.append(_ev(d, 2, "国势", f"考课由“{m[1]}”{'升' if up else '降'}为“{new['grade']}”，国势 {m[2]:.0f} → {new['total']:.0f} 分（{changes_text(was, new)}）。", ["grade_up" if up else "grade_down"]))
            marks["grade"] = [d, new["grade"], new["total"], {k: v["score"] for k, v in new["items"].items()}]
    y0 = int(since.split(".")[0]) if since else 9999
    for y, r in growth(s["history"])["years"]:
        if y >= y0 and r < 0:
            out.append(_ev(d, 2, "国势", f"{y} 年 GDP 全年下降 {-r:.1%}。", ["recession"]))
    w = marks.setdefault("welfare", [old["date"], old["gdp"], old["sol"]])
    if new["sol"] >= w[2]:
        marks["welfare"] = [d, new["gdp"], new["sol"]]
    elif new["sol"] <= w[2] - .5:
        if new["gdp"] > w[1]:
            out.append(_ev(d, 2, "国势", f"自 {w[0]} 以来，GDP 增 {new['gdp'] / w[1] - 1:.1%}，百姓生活水准却由 {w[2]:.1f} 降至 {new['sol']:.1f}。", ["growth_without_welfare"]))
        marks["welfare"] = [d, new["gdp"], new["sol"]]
    return out
