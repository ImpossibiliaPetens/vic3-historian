"""产业账目：把 GDP 拆到行业、州、商品，用来回答“为什么涨、为什么跌”。

游戏的 GDP = 各建筑（产出 - 投入）按市价计的总和，只耗物资不产出的机关、军营、营造不计入。
按此重算与游戏显示的 GDP 相差约 1%，因此两期之差可以拆成“产量”与“物价”两部分，加起来正好等于总变化。
"""
from __future__ import annotations

import re
from collections import defaultdict

from .gamedata import GameData
from .savefile import SaveFile

_STATE = re.compile(rb"\n\tstate=(\d+)")
_TYPE = re.compile(rb"\n\tbuilding=(\S+)")
_STAFF = re.compile(rb"\n\tprevious_staffing=(\d+)")
_GOOD = re.compile(rb"\n\t\t\t(\d+)=\{\s*value=([\d.]+)")
_PRICE = re.compile(rb"\n\t{4}(\d+)=\{\s*value=([\d.]+)")
WEEKS = 52


def _goods(raw: bytes, key: bytes) -> list[tuple[int, float]]:
    i = raw.find(b"\n\t" + key + b"={")
    return [(int(a), float(x)) for a, x in _GOOD.findall(raw, i, raw.find(b"\n\t}", i))] if i >= 0 else []


def _prices(save: SaveFile, gd: GameData, pid: int) -> dict[int, float]:
    """本国所在市场的物价。报价按周更新，取本周与上周的均值，与游戏计算 GDP 时最接近。"""
    raws, market = {}, None
    for k, raw in save.raw_entries("country_manager"):
        i = raw.find(b"current_price_report={")
        if i >= 0:
            raws[k] = raw
        if k == pid:
            m = re.search(rb"\n\tmarket=(\d+)", raw)
            market = m.group(1) if m else None
    owner = pid
    if pid not in raws and market:  # 附属于别国市场，用市场主的报价
        m = re.search(rb"\n" + market + rb"=\{\s*owner=(\d+)\s*\}", save.data, re.S)
        owner = int(m.group(1)) if m else pid
    raw, reports = raws.get(owner, b""), []
    for key in (b"current_price_report={", b"previous_price_report={"):
        i = raw.find(key)
        if i >= 0:
            reports.append({int(a): float(x) for a, x in _PRICE.findall(raw, i, raw.find(b"\n\t\t}", i))})
    return {g: sum(r[g] for r in reports if g in r) / sum(g in r for r in reports) for r0 in reports for g in r0}


def collect(save: SaveFile, gd: GameData, states: dict, pid: int) -> dict:
    """types: {建筑: [增加值, 工人, {商品: 每周净产量}]}；states: {州: {建筑: 增加值}}；goods: {商品: [价格, 产量, 耗用]}。金额为年化英镑。"""
    price, base = _prices(save, gd, pid), {i: c for i, (_, c) in enumerate(gd.goods)}
    p = lambda g: price.get(g) or base.get(g, 0)  # noqa: E731
    types: dict = defaultdict(lambda: [0.0, 0, defaultdict(float)])
    by_state: dict = defaultdict(lambda: defaultdict(float))
    goods: dict = defaultdict(lambda: [0.0, 0.0])
    for _, raw in save.raw_entries("building_manager"):
        m = _STATE.search(raw)
        sid = int(m.group(1)) if m else None
        if sid not in states:
            continue
        out = _goods(raw, b"output_goods")
        if not out:
            continue
        typ, staff = _TYPE.search(raw).group(1).decode(), _STAFF.search(raw)
        t = types[typ]
        t[1] += int(staff.group(1)) if staff else 0
        va = 0.0
        for sign, rows in ((1, out), (-1, _goods(raw, b"input_goods"))):
            for g, q in rows:
                va += sign * q * p(g)
                t[2][g] += sign * q
                goods[g][sign < 0] += q
        t[0] += va
        by_state[sid][typ] += va
    return {
        "types": {k: [round(v * WEEKS), n, {str(g): round(q, 1) for g, q in net.items() if abs(q) >= .05}] for k, (v, n, net) in types.items()},
        "states": {str(s): {k: round(v * WEEKS) for k, v in d.items()} for s, d in by_state.items()},
        "goods": {str(g): [round(p(g), 2), round(o), round(i)] for g, (o, i) in goods.items()},
        "names": [n for n, _ in gd.goods],
    }


def good(e: dict, g: str) -> str:
    """商品内部名。"""
    return e["names"][int(g)] if int(g) < len(e["names"]) else f"goods_{g}"


def compare(a: dict, b: dict) -> dict | None:
    """两份快照之间，GDP 的变化从哪里来。"""
    x, y = a.get("economy"), b.get("economy")
    if not x or not y:
        return None
    px = {g: v[0] for g, v in x["goods"].items()}
    py = {g: v[0] for g, v in y["goods"].items()}
    rows, by_good = [], defaultdict(float)
    for t in set(x["types"]) | set(y["types"]):
        v0, n0, q0 = x["types"].get(t, [0, 0, {}])
        v1, n1, q1 = y["types"].get(t, [0, 0, {}])
        vol = price = 0.0
        parts = []
        for g in set(q0) | set(q1):
            p0, p1 = px.get(g, py.get(g, 0)), py.get(g, px.get(g, 0))
            dq = (q1.get(g, 0) - q0.get(g, 0)) * (p0 + p1) / 2 * WEEKS
            dp = (p1 - p0) * (q0.get(g, 0) + q1.get(g, 0)) / 2 * WEEKS
            vol, price = vol + dq, price + dp
            by_good[g] += dp
            parts.append((dp, g, p0, p1, q0.get(g, 0) + q1.get(g, 0) > 0))
        parts.sort(key=lambda r: -abs(r[0]))
        rows.append({"type": t, "old": v0, "new": v1, "delta": v1 - v0, "volume": round(vol), "price": round(price), "jobs": n1 - n0,
                     "parts": [{"good": g, "effect": round(d), "from": p0, "to": p1, "output": o} for d, g, p0, p1, o in parts[:3]]})
    rows.sort(key=lambda r: -abs(r["delta"]))
    sa, sb = x["states"], y["states"]
    st = []
    for s in set(sa) | set(sb):
        d0, d1 = sa.get(s, {}), sb.get(s, {})
        each = sorted(((d1.get(t, 0) - d0.get(t, 0), t) for t in set(d0) | set(d1)), key=lambda r: -abs(r[0]))
        d = sum(v for v, _ in each)
        same = [t for v, t in each if v * d > 0][:2]
        info = b["states"].get(s) or a["states"].get(s) or {}
        st.append({"region": info.get("region"), "delta": d, "types": same, "gained": s not in a["states"], "lost": s not in b["states"]})
    st.sort(key=lambda r: -abs(r["delta"]))
    t0, t1 = sum(v[0] for v in x["types"].values()), sum(v[0] for v in y["types"].values())
    return {"from": a["date"], "to": b["date"], "old": t0, "new": t1, "delta": t1 - t0, "volume": sum(r["volume"] for r in rows),
            "price": sum(r["price"] for r in rows), "types": rows, "states": st, "gdp": [a["stats"]["gdp"], b["stats"]["gdp"]],
            "goods": sorted(({"good": g, "from": px.get(g, 0), "to": py.get(g, 0), "effect": round(v)} for g, v in by_good.items() if px.get(g) and py.get(g)),
                            key=lambda r: -abs(r["effect"]))}


def cause(r: dict, gd: GameData, names: dict | None = None) -> str:
    """用一句话说明某行业涨跌的主因。"""
    d = r["delta"]
    if not r["old"] or not r["new"]:
        return "新兴之业" if not r["old"] else "已无此业"
    vol, price = r["volume"], r["price"]
    jobs = f"，工人{'增' if r['jobs'] > 0 else '减'} {abs(r['jobs']) / 1e4:,.1f} 万" if abs(r["jobs"]) >= 1000 else ""
    if vol * d > 0 and abs(vol) >= abs(price):
        return ("产量增加" if vol > 0 else "产量下降") + jobs
    hit = next((q for q in r["parts"] if q["effect"] * d > 0), None)
    if not hit:
        return ("产量增加" if vol > 0 else "产量下降") + jobs
    up = hit["to"] > hit["from"]
    return f"{names.get(hit['good'], '?') if names else hit['good']}（{'所产' if hit['output'] else '所用'}）价{'涨' if up else '跌'}，{hit['from']:.0f} → {hit['to']:.0f} 镑"


def summary(c: dict, gd: GameData, names: dict, n=3) -> tuple[list[str], list[str]]:
    """（拉动最多的行业，拖累最多的行业），各为“行业 +1,234 万镑：缘由”。"""
    out = []
    for sign in (1, -1):
        rows = [r for r in c["types"] if r["delta"] * sign > 0][:n]
        out.append([f"{gd.name(r['type'])} {r['delta'] / 1e4:+,.0f} 万镑：{cause(r, gd, names)}" for r in rows])
    return out[0], out[1]


def goods_names(s: dict, gd: GameData) -> dict[str, str]:
    e = s["economy"]
    return {g: gd.name(good(e, g)) for g in set(e["goods"]) | {str(i) for i in range(len(e["names"]))}}
