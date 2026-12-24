"""意识形态打分（指标层）。全部由固定规则计算，每一分都能指回具体的法律、数字或事件。"""
from __future__ import annotations

import json
import math

from . import paths
from .events import is_industry
from .gamedata import GameData
from .snapshot import date_key

AXES = {"economy": ("国家统制", "自由放任"), "politics": ("专制", "民主"), "society": ("传统", "进步"),
        "nation": ("单一民族", "多元包容"), "foreign": ("克制自守", "扩张称霸")}
AXIS_NAME = {"economy": "经济", "politics": "政治", "society": "社会", "nation": "民族", "foreign": "对外"}


def load_weights() -> dict:
    return json.loads((paths.CONFIG_DIR / "weights.json").read_text(encoding="utf-8"))


def clamp(x, lo=-100.0, hi=100.0):
    return max(lo, min(hi, x))


def curve(points, x) -> float:
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def state_share(s: dict) -> float | None:
    """官办产业占全部产业级数的比例（不含机关、军营、自给农业）。"""
    total = gov = 0
    for v in s["buildings"].values():
        for b, (n, g, _) in v.items():
            if is_industry(b):
                total += n
                gov += g
    return gov / total if total else None


def years_between(a: str, b: str) -> float:
    x, y = date_key(a), date_key(b)
    if len(x) < 3 or len(y) < 3:
        return 0.0
    return (y[0] - x[0]) + (y[1] - x[1]) / 12 + (y[2] - x[2]) / 365


def law_axes(laws: dict, w: dict) -> dict[str, int]:
    """只看法律的五轴得分。"""
    out = {}
    for ax in AXES:
        rows = [(w["laws"][l["law"]][ax], w["group_weight"].get(g, 1)) for g, l in laws.items() if ax in w["laws"].get(l["law"], {})]
        out[ax] = round(sum(v * k for v, k in rows) / sum(k for _, k in rows)) if rows else 0
    return out


def score(s: dict, events: list[dict], gd: GameData, w: dict | None = None) -> dict:
    w = w or load_weights()
    curves = w["curves"]
    law_ev = {a: [] for a in AXES}
    act_ev = {a: [] for a in AXES}
    res_ev = {a: [] for a in AXES}

    for group, l in s["laws"].items():
        gw = w["group_weight"].get(group, 1)
        for ax, val in w["laws"].get(l["law"], {}).items():
            law_ev[ax].append((val, gw, f"行《{gd.name(l['law'])}》"))

    # 行为：谁在执政、钱投向哪里、怎样对待反对者与邻国
    gov = {k: v["clout"] for k, v in s["igs"].items() if v["gov"]}
    total = sum(gov.values())
    if total:
        for ax in AXES:
            v = sum(w["ig"].get(k, {}).get(ax, 0) * c for k, c in gov.items()) / total
            if v:
                act_ev[ax].append((v, 1.5, "执政者为" + "、".join(gd.name(k) for k in gov)))
    share = state_share(s)
    if share is not None:
        act_ev["economy"].append((curve(curves["state_share"], share), 3, f"官办产业占 {share:.0%}"))
    inst = s["institutions"]
    care = sum(inst.get(k, 0) for k in ("institution_schools", "institution_health_system", "institution_social_security",
                                        "institution_workplace_safety"))
    act_ev["society"].append((curve(curves["welfare_institutions"], care), 1.5, f"教育、医疗、福利机构投入共 {care} 级"))
    n = len(s["subjects"])
    act_ev["foreign"].append((curve(curves["subjects"], n), 2, f"统领藩属 {n} 国"))
    minority = [m["radicalism"] for m in s["movements"].values() if "minority" in str(m["type"])]
    if minority:
        r = sum(minority) / len(minority)
        res_ev["nation"].append((curve(curves["minority_unrest"], r), 1, f"{len(minority)} 个少数群体运动，平均激进度 {r:.0%}"))
    if any(d.startswith("decree_violent_suppression") for d in s["decrees"]):
        act_ev["politics"].append((-90, 2, "正以暴力镇压地方"))
    if s.get("suppressing"):
        act_ev["politics"].append((-80, 1.5, "正在打压在野势力"))

    push = dict.fromkeys(AXES, 0.0)
    why = {a: [] for a in AXES}
    seen = set()
    for e in events:
        if e.get("void"):
            continue
        for t in e["tags"]:
            if t in ("privatize", "nationalize", "subsidy"):  # 零碎买卖每半年只计一次，判定不因存档疏密而变
                half = (t, date_key(e["date"])[0], date_key(e["date"])[1:2] >= (7,))
                if half in seen:
                    continue
                seen.add(half)
            for ax, val in w["event_tags"].get(t, {}).items():
                age = max(0.0, years_between(e["date"], s["date"]))
                # 标志性事件只衰减到一半为止，普通操作随时间淡去
                k = 0.5 ** (age / w["half_life_years"])
                if t in w["milestones"]:
                    k = max(k, 0.5)
                push[ax] += val * k
                why[ax].append(e)
    for ax, v in push.items():
        if v:
            last = why[ax][-1]
            act_ev[ax].append((clamp(v), 1.5, f"旧事 {len(why[ax])} 桩，如 {last['date']} {last['text'].removeprefix('（追记）')}"))

    st = s["stats"]
    if st["pop"]:
        v = st["voters"] / st["pop"]
        res_ev["politics"].append((curve(curves["voters"], v), 1, f"有选举权者占人口 {v:.1%}"))
    if st["literacy"] is not None:
        res_ev["society"].append((curve(curves["literacy"], st["literacy"]), 1, f"识字率 {st['literacy']:.0%}"))
    if st["sol"] is not None:
        res_ev["society"].append((curve(curves["sol"], st["sol"]), 1, f"民生水准 {st['sol']:.1f}"))

    axes, evidence, gaps = {}, {}, []
    layers = {}
    for ax in AXES:
        num = den = 0.0
        layers[ax] = {}
        for name, items in (("制度", law_ev[ax]), ("行为", act_ev[ax]), ("结果", res_ev[ax])):
            tw = sum(i[1] for i in items)
            if not tw:
                continue
            m = sum(i[0] * i[1] for i in items) / tw
            layers[ax][name] = round(m)
            num += m * w["layers"][name]
            den += w["layers"][name]
        axes[ax] = round(num / den) if den else 0
        items = [(v * k, v, t) for v, k, t in law_ev[ax] + act_ev[ax] + res_ev[ax] if v]
        items.sort(key=lambda i: -abs(i[0]))
        evidence[ax] = [{"text": t, "value": round(v)} for _, v, t in items[:6]]
        if "制度" in layers[ax] and "行为" in layers[ax]:
            gaps.append((abs(layers[ax]["制度"] - layers[ax]["行为"]), ax))

    dist = sorted((math.dist([axes[a] for a in AXES], t["at"]), t["name"], t["motto"]) for t in w["archetypes"])
    d0, d1 = dist[0][0], dist[1][0]
    gaps.sort(reverse=True)
    consistency = round(100 - sum(g for g, _ in gaps) / len(gaps) / 2) if gaps else 100
    hyp = None
    if gaps and gaps[0][0] >= 30:
        ax = gaps[0][1]
        a, b = layers[ax]["制度"], layers[ax]["行为"]
        hyp = f"{AXIS_NAME[ax]}上，法度{_lean(ax, a)}，行事却{_lean(ax, b)}"
    return {"date": s["date"], "axes": axes, "layers": layers, "evidence": evidence,
            "label": dist[0][1], "motto": dist[0][2], "second": dist[1][1],
            "confidence": round(clamp(50 + (d1 - d0) * 1.5 - d0 / 4, 5, 95)),
            "consistency": consistency, "hypocrisy": hyp, "state_share": round(share, 4) if share is not None else None}


def _lean(ax, v) -> str:
    lo, hi = AXES[ax]
    if abs(v) < 15:
        return "居中"
    return ("略偏" if abs(v) < 40 else "偏向" if abs(v) < 70 else "极重") + (hi if v > 0 else lo)


def describe(ax: str, v: float) -> str:
    return _lean(ax, v)


def trajectory(history: list[dict]) -> str | None:
    """history: 按时间排列的打分结果。标签变化过才有轨迹。"""
    labels = []
    for h in history:
        if not labels or labels[-1][1] != h["label"]:
            labels.append((h["date"], h["label"]))
    if len(labels) < 2:
        return None
    return " → ".join(f"{d.split('.')[0]} {n}" for d, n in labels[-4:])
