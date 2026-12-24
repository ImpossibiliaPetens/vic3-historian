"""内战的战局进程与战后清算。全部由历次快照推出，不另存一份，读旧档回溯时自然跟着改。"""
from __future__ import annotations

from . import strife
from .events import _ev
from .gamedata import GameData
from .ideology import years_between
from .snapshot import date_key

SIDES = strife.SIDES


def log(g, key: str) -> list[dict]:
    """这场内战在历次存档里的样子，按时间排列。"""
    out = []
    for t in reversed(g.timeline):
        s = g.snapshot(t["date"])
        w = next((w for w in (s or {}).get("strife") or [] if w["key"] == key and w["rebel"]), None)
        if w:
            out.append({"date": t["date"], **{k: {f: w[k].get(f) for f in ("soldiers", "dead", "support")} for k in SIDES}})
            since = w["since"]
        elif out and date_key(t["date"]) < date_key(since):
            break
    return out[::-1]


def trend(rows: list[dict]) -> dict | None:
    """近三个月左右，每月战意与死者的变化。"""
    if len(rows) < 2:
        return None
    b = rows[-1]
    a = min(rows[:-1], key=lambda r: abs(years_between(r["date"], b["date"]) - .25))
    m = years_between(a["date"], b["date"]) * 12
    if m < .5:
        return None
    out = {"from": a["date"], "months": m}
    for k in SIDES:
        x, y = a[k], b[k]
        ok = x["support"] is not None and y["support"] is not None
        out[k] = {"support": (y["support"] - x["support"]) / m if ok else None, "dead": max(0, y["dead"] - x["dead"]) / m}
    return out


def trend_text(rows: list[dict]) -> str:
    t = trend(rows)
    if not t:
        return ""
    out = []
    for k, name in SIDES.items():
        v, now = t[k]["support"], rows[-1][k]["support"]
        s = f"{name}月均死 {t[k]['dead'] / 1e4:.1f} 万"
        if v is not None:
            s += f"，战意月{'减' if v < 0 else '增'} {abs(v):.1f}"
            if v < -.5 and now > 0:
                s += f"，照此约 {max(1, round(now / -v))} 个月后归零"
        out.append(s)
    return f"自 {t['from']} 以来：" + "；".join(out) + "。"


def table(rows: list[dict], limit=12) -> str:
    """给史官看的逐期数字。"""
    step = max(1, -(-len(rows) // limit))
    pick = rows[::-1][::step][::-1]
    num = lambda x: "不详" if x is None else f"{x:.0f}"  # noqa: E731
    return "战局进程（朝廷/叛党）：" + "；".join(
        f"{r['date']} 在伍 {r['court']['soldiers'] / 1e4:.0f}/{r['rebel']['soldiers'] / 1e4:.0f} 万，累计死 {r['court']['dead'] / 1e4:.1f}/{r['rebel']['dead'] / 1e4:.1f} 万，"
        f"战意 {num(r['court']['support'])}/{num(r['rebel']['support'])}" for r in pick) + "。"


# ---------- 战后 ----------
def _span(a: str, b: str) -> str:
    m = max(1, round(years_between(a, b) * 12))
    return " ".join([f"{m // 12} 年"] * (m >= 12) + [f"{m % 12} 个月"] * (m % 12 > 0))


def _change(x, y, fmt) -> str:
    return f"{fmt(x)} → {fmt(y)}（{y / x - 1:+.0%}）"


def _igs(base: dict | None, s: dict, names, gd) -> str:
    out = []
    for i in names:
        now = s["igs"].get(i)
        old = ((base or {}).get("igs") or {}).get(i)
        if now:
            out.append(gd.name(i) + (f" {old['clout']:.0%} → {now['clout']:.0%}" if old else f" {now['clout']:.0%}") + ("，在朝" if now["gov"] else "，在野"))
    return "；".join(out)


def _laws(rows: list[dict], s: dict, gd) -> str:
    out = []
    for r in rows:
        now = s["laws"].get(r["group"], {}).get("law")
        end = "仍行" if now == r["court"] else "已废，今行叛党所主之《%s》" % gd.name(now) if now == r["rebel"] else "已废，今行《%s》" % gd.name(now)
        out.append(f"朝廷《{gd.name(r['court'])}》{end}")
    return "；".join(out)


def settle(g, w: dict, s: dict, gd: GameData) -> list[dict]:
    """战事了结之时。w 是最后一份战时存档里的样子，s 是了结后的快照。"""
    before = [t["date"] for t in g.timeline if date_key(t["date"]) <= date_key(w["since"])]
    base = g.snapshot(before[-1]) if before else None
    igs = [i["ig"] for i in w["igs"]] or [i["ig"] for i in w["rebel"]["gov"]]
    rows = strife.disputes(w, gd)
    dead = {k: w[k].get("dead", 0) for k in SIDES}
    st = s["stats"]
    t = [f"战后清算：历时 {_span(w['since'], s['date'])}",
         f"死者朝廷 {dead['court'] / 1e4:.1f} 万、叛党 {dead['rebel'] / 1e4:.1f} 万（据最后一份战时存档，或有少计）"]
    if base:
        o = base["stats"]
        t.append(f"比之战前（{base['date']}）：GDP " + _change(o["gdp"], st["gdp"], lambda v: f"{v / 1e8:.2f} 亿镑")
                 + "，人口 " + _change(o["pop"], st["pop"], lambda v: f"{v / 1e4:,.0f} 万")
                 + f"，激进派 {o['radicals'] / max(1, o['pop']):.0%} → {st['radicals'] / max(1, st['pop']):.0%}，州 {len(base['states'])} → {len(s['states'])}")
    data = {"war": w["key"], "name": w["rebel"]["name"], "me": w["me"], "igs": igs, "laws": rows, "dead": sum(dead.values()), "ended": s["date"],
            "base": base and {"date": base["date"], "gdp": base["stats"]["gdp"], "igs": {i: base["igs"][i] for i in igs if i in base["igs"]}},
            "gdp": st["gdp"], "igs_end": {i: s["igs"][i] for i in igs if i in s["igs"]}}
    out = [_ev(s["date"], 3, "内乱", "。".join(t) + "。", ["civil_war_account"], **data)]
    t = []
    if igs:
        t.append("挑起者的势力，战前与今：" + _igs(base, s, igs, gd))
    if rows:
        t.append("所争之法：" + _laws(rows, s, gd))
    if t:
        out.append(_ev(s["date"], 2, "内乱", "。".join(t) + "。", ["civil_war_legacy"]))
    return out


def later(g, a: dict, s: dict, fresh: list[dict], gd: GameData) -> list[dict]:
    """战后的事：满一年回访；所争之法若自行废去，也记一笔。"""
    out, live = [], g.live_events()
    seen = {e["data"].get("war") for e in live if "civil_war_year" in e["tags"]}
    past = [e["data"] for e in live if "civil_war_account" in e["tags"]]
    for d in past:
        if d["war"] in seen or years_between(d["ended"], s["date"]) < 1:
            continue
        t = [f"{d['name']}了结已满一年", "GDP 较了结时 " + f"{s['stats']['gdp'] / d['gdp'] - 1:+.0%}"
             + (f"，较战前 {s['stats']['gdp'] / d['base']['gdp'] - 1:+.0%}" if d["base"] else "")]
        if d["igs"]:
            t.append("挑起者的势力，战前与今：" + _igs(d["base"], s, d["igs"], gd))
        if d["laws"]:
            t.append("所争之法：" + _laws(d["laws"], s, gd))
        out.append(_ev(s["date"], 2, "内乱", "。".join(t) + "。", ["civil_war_year"], war=d["war"]))
    now = [{"name": w["rebel"]["name"], "me": w["me"], "laws": strife.disputes(w, gd), "dead": sum(w[k].get("dead", 0) for k in SIDES), "on": True}
           for w in a.get("strife") or [] if w["rebel"] and any(x["key"] == w["key"] for x in s.get("strife") or [])]
    for e in fresh:
        if "law_change" not in e["tags"]:
            continue
        for d in now + past[::-1]:
            hit = next((r for r in d["laws"] if r["group"] == e["data"]["group"] and r[d["me"]] == e["data"]["old"]), None)
            if hit:
                out.append(_ev(e["date"], 3, "内乱", f"{'内战未息，朝廷' if d.get('on') else '当年'}为《{gd.name(e['data']['old'])}》与{d['name']}相争，死者 {d['dead'] / 1e4:.1f} 万，今此法"
                               + ("" if d.get("on") else "竟") + f"废，改行《{gd.name(e['data']['new'])}》"
                               + ("，正是对方所求" if hit["rebel" if d["me"] == "court" else "court"] == e["data"]["new"] else "") + "。", ["civil_war_reversal"]))
                break
    return out
