"""利维坦画像：把国家当作一头巨兽来描述。六个部位各 0-100，均由快照直接算出。"""
from __future__ import annotations

import math

from .gamedata import GameData
from .ideology import curve, state_share, years_between

PARTS = ["体量", "触手", "牙齿", "胃口", "心脏", "手"]


def _log(x, lo, hi) -> float:
    if not x or x <= lo:
        return 0
    return min(100, 100 * math.log(x / lo) / math.log(hi / lo))


def measure(s: dict, events: list[dict], gd: GameData) -> dict:
    st, inst, b = s["stats"], s["institutions"], s["budget"]
    pop = max(1, st["pop"])
    law = {g.removeprefix("lawgroup_"): l["law"] for g, l in s["laws"].items()}
    share = state_share(s) or 0

    size = 0.5 * _log(st["gdp"], 1e6, 3e9) + 0.5 * _log(pop, 5e5, 7e8)
    n = len(s["subjects"])
    admin = sum(v.get("building_government_administration", [0])[0] for v in s["buildings"].values())
    reach = 0.5 * curve([[0, 5], [3, 35], [12, 70], [40, 100]], n) + 0.5 * curve(
        [[0, 0], [0.5, 40], [2, 75], [6, 100]], admin / (pop / 1e6))
    soldiers = st["soldiers"] / pop
    teeth = 0.6 * curve([[0, 0], [0.002, 35], [0.006, 65], [0.02, 100]], soldiers) + 0.4 * _log(st["soldiers"], 5e3, 2e6)
    violent = any(d.startswith("decree_violent_suppression") for d in s["decrees"])
    teeth += 15 * violent + 5 * inst.get("institution_police", 0) * (law.get("policing") == "law_militarized_police")
    recent = [e for e in events if not e.get("void") and years_between(e["date"], s["date"]) <= 10
              and {"aggression", "war_offensive", "subject_gained", "land_gained"} & set(e["tags"])]
    hunger = min(100, 100 * (1 - 0.75 ** sum(1 + 0.05 * e["data"].get("count", 1) for e in recent)))
    care = sum(inst.get(k, 0) for k in ("institution_schools", "institution_health_system", "institution_social_security",
                                        "institution_workplace_safety"))
    rad = st["radicals"] / pop
    heart = (0.45 * curve([[5, 0], [10, 30], [14, 55], [20, 90], [25, 100]], st["sol"] or 0)
             + 0.35 * curve([[0, 0], [5, 45], [10, 75], [20, 100]], care)
             + 0.20 * curve([[0, 100], [0.1, 55], [0.25, 0]], rad))
    tax = ["very_low", "low", "medium", "high", "very_high"].index(b["tax"]) if b["tax"] in (
        "very_low", "low", "medium", "high", "very_high") else 2
    hand = 0.7 * curve([[0, 0], [0.15, 30], [0.4, 65], [0.8, 100]], share) + 0.3 * (tax * 25)

    vals = {"体量": size, "触手": reach, "牙齿": teeth, "胃口": hunger, "心脏": heart, "手": hand}
    vals = {k: round(max(0, min(100, v))) for k, v in vals.items()}
    basis = {
        "体量": f"人口 {pop / 1e4:,.0f} 万，国内生产总值 {(st['gdp'] or 0) / 1e6:,.0f} 百万镑",
        "触手": f"藩属 {n} 国，行政机构 {admin} 级",
        "牙齿": f"现役军人 {st['soldiers'] / 1e4:,.1f} 万" + ("，正以暴力镇压地方" if violent else ""),
        "胃口": f"近十年扩张之举 {len(recent)} 桩",
        "心脏": f"民生水准 {st['sol'] or 0:.1f}，教育医疗福利投入 {care} 级，激进者占 {rad:.0%}",
        "手": f"官办产业占 {share:.0%}，税率{gd.name(b['tax'])}",
    }
    return {"date": s["date"], "parts": vals, "basis": basis, "portrait": _portrait(vals)}


def _pick(v, words):
    return words[min(len(words) - 1, int(v / 100 * len(words)))]


def _portrait(v) -> str:
    return (f"此兽{_pick(v['体量'], ['身形瘦小', '体格中等', '体躯庞大', '巨若山岳'])}，"
            f"{_pick(v['牙齿'], ['齿钝如羊', '齿已微露', '獠牙森然', '满口利刃'])}；"
            f"触手{_pick(v['触手'], ['蜷缩不出', '仅及四邻', '伸向远方', '缠绕半个世界'])}，"
            f"胃口{_pick(v['胃口'], ['寡淡', '渐开', '旺盛', '不知餍足'])}。"
            f"其心{_pick(v['心脏'], ['冷硬如铁', '尚存微温', '颇知冷暖', '温热可感'])}，"
            f"其手{_pick(v['手'], ['拢于袖中', '时时拨弄算盘', '紧握工厂与银库', '无处不在'])}。")
