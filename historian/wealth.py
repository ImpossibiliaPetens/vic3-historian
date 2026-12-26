"""财富志：钱在谁手里、堆在哪里、谁家在发。

收入取自每个人口组的周账（weekly_budget）前七项：工资、自给、家眷做工、（空）、分红、外来与福利两项；后面几项是支出。
存档不记个人，最富 1% 是把各人口组按人均收入排队后取前 1%，组内视为均等，所以是略偏低的近似值。
"""
from __future__ import annotations

import re
from collections import defaultdict

from .gamedata import GameData
from .savefile import SaveFile

UPPER = {"aristocrats", "capitalists"}
MIDDLE = {"academics", "bureaucrats", "clergymen", "engineers", "farmers", "officers", "shopkeepers"}
STRATA = {"upper": "上层", "middle": "中层", "lower": "下层"}
HOUSES = {"building_manor_house": "manor", "building_financial_district": "finance"}
KIND = {"manor": "庄园", "finance": "金融区"}
PHASE = {1: "宽松", 2: "繁荣", 3: "狂热", 4: "恐慌", 5: "清算", 6: "萧条"}
PANIC = 4
SHIFT = .05  # 最富 1% 的占比较上次见诸记载时变动五个百分点，才算大变
# 六刻度：名称、变量、刻度两端、低与高时的说法
GAUGES = [("利率", "rate", 1, 20, "银贱", "银贵"), ("信用", "credit", 0, 200, "少借", "滥借"), ("流动性", "liq", 0, 100, "钱紧", "钱滥"),
          ("股价", "heat", .3, 4, "低于利润", "脱离利润"), ("物价", "infl", -20, 60, "跌", "涨"), ("信心", "conf", 0, 100, "惶惶", "高涨")]

_TYPE = re.compile(rb"\n?\ttype=(\w+)")
_WORK = re.compile(rb"\n\tworkforce=(\d+)")
_DEP = re.compile(rb"\n\tdependents=(\d+)")
_LOC = re.compile(rb"\n\tlocation=(\d+)")
_BUDGET = re.compile(rb"weekly_budget=\{ ([^}]*)\}")
_BUILDING = re.compile(rb"\n\tbuilding=(\S+)")
_STATE = re.compile(rb"\n\tstate=(\d+)")
_LEVELS = re.compile(rb"\n\tlevels=(\d+)")
_OWNER = re.compile(rb"identity=\{\s*building=(\d+)")
_COMPANY = re.compile(rb"\n\tcompany_type=(\S+)")
_REGIONAL = re.compile(rb"\n\tregional_hqs=\{([^}]*)\}")


def share_of_richest(rows: list[tuple[float, float]], part=.01) -> float | None:
    """rows: (总收入, 人数)。人均最高的那一部分人占总收入的比重，跨在线上的一组按人数切开。"""
    rows = [(max(0.0, x), n) for x, n in rows if n > 0]
    total, left = sum(x for x, _ in rows), sum(n for _, n in rows) * part
    if total <= 0:
        return None
    got = 0.0
    for x, n in sorted(rows, key=lambda r: -r[0] / r[1]):
        take = min(n, left)
        got += x * take / n
        left -= take
        if left <= 0:
            break
    return round(got / total, 4)


def variables(me: dict, prefix="hb_") -> dict[str, float]:
    """国家身上以 prefix 开头的变量。存档里数值放大了十万倍。"""
    data = me.get("variables")
    rows = data.get("data") if isinstance(data, dict) else None
    out = {}
    for v in rows if isinstance(rows, list) else [rows]:
        d = v.get("data") if isinstance(v, dict) else None
        name = str(v.get("flag", "")) if d else ""
        x = d.get("identity") if isinstance(d, dict) else None
        if not name.startswith(prefix) or not isinstance(x, (int, float)):
            continue
        if d.get("type") == "value":
            out[name[len(prefix):]] = round(x / 1e5, 4)
        elif d.get("type") == "boolean":
            out[name[len(prefix):]] = int(x)
    return out


def _holdings(save: SaveFile, states: dict, pid: int) -> dict[str, int]:
    """公司与各地庄园、金融区名下的产业级数。只算在册产业，不算自给农田与自家总部。"""
    kind, holder = {}, {}
    for k, raw in save.raw_entries("building_manager"):
        b, s = _BUILDING.search(raw), _STATE.search(raw)
        if not b:
            continue
        t, sid = b.group(1).decode(), int(s.group(1)) if s else None
        kind[k] = t
        if t in HOUSES and sid in states:
            holder[k] = f"{HOUSES[t]}:{states[sid]['region']}"
    for _, raw in save.raw_entries("companies", b"country=%d\n" % pid):
        c, hq, more = _COMPANY.search(raw), _BUILDING.search(raw), _REGIONAL.search(raw)
        if not c or raw.find(b"\n\tcountry=%d\n" % pid) < 0:
            continue
        for b in ([hq.group(1)] if hq else []) + (more.group(1).split() if more else []):
            holder[int(b)] = "company:" + c.group(1).decode().strip('"')
    own: dict = defaultdict(int)
    for _, raw in save.raw_entries("building_ownership_manager"):
        o, b, n = _OWNER.search(raw), _BUILDING.search(raw), _LEVELS.search(raw)
        if not (o and b and n) or int(o.group(1)) not in holder:
            continue
        src, dst = int(o.group(1)), int(b.group(1))
        if src != dst and not kind.get(dst, "").startswith("building_subsistence"):
            own[holder[src]] += int(n.group(1))
    return dict(sorted(own.items(), key=lambda r: -r[1]))


def collect(save: SaveFile, states: dict, me: dict, pid: int) -> dict:
    """金额均为英镑；收入为每周。"""
    pop, inc, wage, div, rows = defaultdict(int), defaultdict(float), 0.0, 0.0, []
    for _, raw in save.raw_entries("pops"):
        loc = _LOC.search(raw)
        if not loc or int(loc.group(1)) not in states:
            continue
        t, w, d, b = _TYPE.search(raw), _WORK.search(raw), _DEP.search(raw), _BUDGET.search(raw)
        n = (int(w.group(1)) if w else 0) + (int(d.group(1)) if d else 0)
        if not n:
            continue
        job = t.group(1).decode() if t else ""
        s = "upper" if job in UPPER else "middle" if job in MIDDLE else "lower"
        first = [max(0.0, float(x)) for x in b.group(1).split()[:7]] if b else []
        x = sum(first)
        pop[s] += n
        inc[s] += x
        rows.append((x, n))
        if len(first) > 4:
            wage, div = wage + first[0], div + first[4]
    bg = me.get("budget") or {}
    out = {
        "top1": share_of_richest(rows), "strata": {s: [pop[s], round(inc[s])] for s in STRATA},
        "wages": round(wage), "dividends": round(div),
        "pool": round(bg.get("investment_pool") or 0), "cash": round(max(0, bg.get("money") or 0)),
        "debt": round((bg.get("principal") or 0) - min(0, bg.get("money") or 0)), "limit": round(bg.get("credit") or 0),
        "holdings": _holdings(save, states, pid),
    }
    hb = {k: v for k, v in variables(me).items() if not k.startswith("h_")}  # 近两年的序列不必重存
    if hb:
        out["hb"] = hb
    return out


def brief(w: dict | None) -> dict | None:
    """放进历年表的一小份，不含发家榜。"""
    if not w:
        return None
    out = {k: w[k] for k in ("top1", "strata", "pool", "cash", "debt")}
    if w.get("hb"):
        out["hb"] = {k: v for k, v in w["hb"].items() if k in PHASED}
    return out


PHASED = {"phase", "r_phase", *(g[1] for g in GAUGES), *("r_" + g[1] for g in GAUGES)}


def shares(w: dict) -> dict[str, tuple[float, float, float]]:
    """各阶层：（占人口，占收入，人均周入镑）。"""
    p, x = sum(v[0] for v in w["strata"].values()) or 1, sum(v[1] for v in w["strata"].values()) or 1
    return {s: (n / p, i / x, i / n if n else 0.0) for s, (n, i) in w["strata"].items()}


def gap(w: dict) -> float | None:
    """上层人均收入是下层的几倍。"""
    s = shares(w)
    return s["upper"][2] / s["lower"][2] if s["lower"][2] else None


def money(x: float) -> str:
    if x < 0:  # 投资池可能一时被扣成负数
        return "亏 " + money(-x)
    return "无" if not x else f"{x / 1e8:,.2f} 亿镑" if x >= 1e8 else f"{x / 1e4:,.0f} 万镑" if x >= 1e4 else f"{x:,.0f} 镑"


def change(old: float, new: float) -> str:
    d = new - old
    return "持平" if abs(d) < max(1e4, abs(old) * .005) else ("增 " if d > 0 else "减 ") + money(abs(d))


def house(key: str, gd: GameData) -> str:
    kind, _, name = key.partition(":")
    return gd.name(name) + KIND.get(kind, "")


def ranking(old: dict | None, new: dict, n=5) -> tuple[list, list]:
    """（发家者，败落者），各为 [名, 旧级数, 新级数]，按增减排列。"""
    a, b = (old or {}).get("holdings"), new["holdings"]
    if a is None:
        return [], []
    rows = [[k, a.get(k, 0), b.get(k, 0)] for k in {*a, *b}]
    rows.sort(key=lambda r: (r[1] - r[2], -r[2], r[0]))
    return [r for r in rows if r[2] > r[1]][:n], [r for r in reversed(rows) if r[2] < r[1]][:n]


def gauges(w: dict) -> list[dict]:
    """户部六刻度。衙门报上来的数（r_）优先：真数玩家在游戏里也看不到，史官不宜泄底。"""
    hb, out = w.get("hb") or {}, []
    for name, key, lo, hi, low, high in GAUGES:
        v = hb.get("r_" + key, hb.get(key))
        if key == "heat" and "r_stock" in hb and "r_heat" not in hb and hb.get("fund"):
            v = hb["r_stock"] / hb["fund"]
        if v is None:
            continue
        mid = {"rate": 8, "heat": 1, "infl": 0, "credit": 60}.get(key, (lo + hi) / 2)  # 各刻度的常态不在正中
        at = max(-1.0, min(1.0, (v - mid) / ((hi - mid) if v >= mid else (mid - lo))))
        text = f"{v:.1f}%" if key in ("rate", "infl") else f"{v:.0f}%" if key == "credit" else f"{v:.2f} 倍" if key == "heat" else f"{v:.0f}"
        out.append({"name": name, "value": v, "text": text, "at": at, "mood": low if at < -.2 else high if at > .2 else "平"})
    return out


def phase(w: dict | None) -> int | None:
    hb = (w or {}).get("hb") or {}
    v = hb.get("r_phase", hb.get("phase"))
    return round(v) if v is not None and round(v) in PHASE else None


def news(prev: dict | None, new: dict | None, date: str, marks: dict, ev) -> list[dict]:
    """集中程度大变、恐慌爆发。marks 记着上次记载时的占比，存档再勤也不会漏掉慢慢的变化。"""
    out = []
    if not new:
        return out
    top = new["top1"]
    if top is not None:
        old = marks.get("top1")
        if not old:
            marks["top1"] = [date, top]
        elif round(abs(top - old[1]), 4) >= SHIFT:
            marks["top1"] = [date, top]
            up = top > old[1]
            out.append(ev(date, 2, "财富", f"财富{'愈聚' if up else '稍散'}：最富百分之一者所得，自 {old[0]} 的 {old[1]:.0%} {'升至' if up else '降至'} {top:.0%}。",
                          ["wealth_up" if up else "wealth_down"], top1=top))
    now, was = phase(new), phase(prev)
    if now == PANIC and was != PANIC:
        g = {x["name"]: x["text"] for x in gauges(new)}
        out.append(ev(date, 3, "财富", "市面恐慌：钱庄挤兑，股价崩落" + (f"，其时信用 {g['信用']}，信心 {g['信心']}" if {"信用", "信心"} <= set(g) else "") + "。", ["panic"]))
    elif was == PANIC and now not in (None, PANIC):
        out.append(ev(date, 2, "财富", f"恐慌止息，市面转入{PHASE[now]}。", ["panic_end"]))
    return out


def remark(w: dict, old: dict | None, since="去年") -> str:
    """按语：只据数字说话的一两句。"""
    g, s = gap(w), shares(w)
    out = [f"上层占人口 {s['upper'][0]:.1%}，得全国所入 {s['upper'][1]:.0%}" + (f"，一人抵下层 {g:,.0f} 人" if g else "") + "。"]
    if w["pool"] > 0 and w["debt"] > w["cash"]:
        out.append(f"民间闲银 {money(w['pool'])}，朝廷却负债 {money(w['debt'])}，两不相通。")
    elif w["cash"] > w["pool"]:
        out.append("银聚于上，国库厚于民间。")
    if old and old.get("top1") and w["top1"]:
        d = w["top1"] - old["top1"]
        out.append(f"较 {since} 益聚于富室。" if d >= .01 else f"较 {since} 稍散于众。" if d <= -.01 else f"较 {since} 无大出入。")
    return "".join(out)


def is_mark(e: dict) -> bool:
    """值得标在财富走势上的大事：改税法、改税率、内战、恐慌、集中大变。"""
    t = set(e["tags"])
    if t & {"panic", "wealth_up", "wealth_down"} or e["level"] == 3 and t & {"civil_war", "revolt_crushed", "civil_war_end"}:
        return True
    return e["data"].get("group") == "lawgroup_taxation" or e["kind"] == "财政" and "税率" in e["text"]
