"""各国发展指标。对存档里每一个百万人口以上的国家用同一套算法，才能排名、比较。

人口数据逐组读取（一局后期约十几万组），就业、收入差距、产业结构都由此直接汇总，不靠估计。
"""
from __future__ import annotations

import re
from collections import defaultdict

from .gamedata import GameData
from .savefile import SaveFile, as_list, parse

MIN_POP = 1_000_000
_CORE = re.compile(rb"\ttype=(\w+)")
_WORK = re.compile(rb"\n\tworkforce=(\d+)")
_DEP = re.compile(rb"\n\tdependents=(\d+)")
_LOC = re.compile(rb"\n\tlocation=(\d+)")
_PLACE = re.compile(rb"\n\tworkplace=(\d+)")
_BUDGET = re.compile(rb"weekly_budget=\{ ([^}]*)\}")
_FOOD = re.compile(rb"food_security=\{\s*value=([\d.]+)")
_COUNTRY = re.compile(rb"\n\tcountry=(\d+)")
_BUILDING = re.compile(rb"\n\tbuilding=(\S+)")


def series(trend) -> list:
    try:
        return trend["channels"]["0"]["values"]
    except (KeyError, TypeError):
        return []


def _sub(raw: bytes, key: bytes) -> dict:
    """只解析一个国家条目里的某一小块；整条解析要慢十倍。"""
    i = raw.find(b"\n\t" + key + b"={")
    if i < 0:
        return {}
    j = raw.find(b"\n\t}", i)
    v = parse(raw[i:j + 3].decode("utf-8", "replace")).get(key.decode())
    return v if isinstance(v, dict) else {}


def days(date: str) -> int:
    y, m, d = (int(x) for x in str(date).split(".")[:3])
    return y * 365 + (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)[m - 1] + d - 1


def ago(values: list, step_days: float, years: float) -> float | None:
    i = len(values) - 1 - round(years * 365 / step_days)
    return values[i] if 0 <= i < len(values) else None


def gini(rows: list[tuple[float, int]]) -> float | None:
    """rows: (人均收入, 人数)。"""
    rows = sorted(r for r in rows if r[1] > 0)
    people = sum(n for _, n in rows)
    total = sum(x * n for x, n in rows)
    if not people or total <= 0:
        return None
    area = cum = 0.0
    for x, n in rows:
        area += n * (cum + x * n / 2)
        cum += x * n
    return round(max(0.0, 1 - 2 * area / (people * total)), 4)


def collect(save: SaveFile, gd: GameData, names: dict[int, str], player: int) -> dict[str, dict]:
    owner, sector = {}, {}
    for k, raw in save.raw_entries("states"):
        m = _COUNTRY.search(raw)
        if m:
            owner[k] = int(m.group(1))
    for k, raw in save.raw_entries("building_manager"):
        m = _BUILDING.search(raw)
        if m:
            sector[k] = gd.sectors.get(m.group(1).decode(), "城")

    agg = defaultdict(lambda: {"pop": 0, "work": 0, "idle": 0, "food": 0.0, "jobs": defaultdict(int), "live": defaultdict(int), "inc": []})
    for _, raw in save.raw_entries("pops"):
        loc = _LOC.search(raw)
        c = owner.get(int(loc.group(1))) if loc else None
        if c is None:
            continue
        w = _WORK.search(raw)
        d = _DEP.search(raw)
        w, d = int(w.group(1)) if w else 0, int(d.group(1)) if d else 0
        n = w + d
        if not n:
            continue
        a = agg[c]
        a["pop"] += n
        a["work"] += w
        p = _PLACE.search(raw)
        if p:
            s = sector.get(int(p.group(1)), "城")
            a["jobs"][s] += w
            a["live"][s] += n
        else:
            a["idle"] += w
        f = _FOOD.search(raw)
        if f:
            a["food"] += n * float(f.group(1))
        b = _BUDGET.search(raw)
        inc = sum(x for x in map(float, b.group(1).split()) if x > 0) if b else 0.0
        a["inc"].append((inc / n, n))

    tech = {}
    for _, raw in save.raw_entries("technology"):
        m, t = _COUNTRY.search(raw), re.search(rb"acquired_technologies=\{([^}]*)\}", raw)
        if m and t:
            tech[int(m.group(1))] = len(t.group(1).split())

    rows, longest = {}, {}
    for k, raw in save.raw_entries("country_manager"):
        a = agg.get(k)
        if not a or (a["pop"] < MIN_POP and k != player):
            continue
        t = {x: _sub(raw, x.encode()) for x in ("gdp", "avgsoltrend", "literacy", "prestige")}
        if not (series(t["gdp"]) and series(t["avgsoltrend"]) and series(t["literacy"])):
            continue
        rate = t["gdp"].get("sample_rate")
        longest[rate] = max(longest.get(rate, 0), len(series(t["gdp"])))
        rows[k] = (a, raw, t, rate)
    # 各国曲线的记录间隔不同，存档也没有直接写明；以同类中自开局便存在的国家反推
    span = days(save.head("date")) - days("1836.1.1")
    out = {}
    for k, (a, raw, t, rate) in rows.items():
        step = 7.0 if rate == 28 else max(1.0, span / max(1, longest[rate] - 1))
        g, sol, lit, pre = (series(t[x]) for x in ("gdp", "avgsoltrend", "literacy", "prestige"))

        def num(key):
            m = re.search(rb"\b" + key + rb"=(-?[\d.]+)", raw)
            return float(m.group(1)) if m else 0.0
        pop = a["pop"]
        jobs, live = sum(a["jobs"].values()) or 1, sum(a["live"].values()) or 1
        income = sum(x for x in as_list(_sub(raw, b"budget").get("weekly_income")) if isinstance(x, (int, float)))
        before = ago(g, step, 1)
        out[str(k)] = {
            "name": names.get(k, "不详"), "pop": pop, "gdp": g[-1], "growth": round(g[-1] / before - 1, 4) if before else None,
            "gdp_pc": round(g[-1] / pop, 4), "literacy": lit[-1], "sol": sol[-1], "food": round(a["food"] / pop, 4),
            "unemployment": round(a["idle"] / a["work"], 4) if a["work"] else 0.0, "gini": gini(a["inc"]),
            "industry": round((a["jobs"]["工"] + a["jobs"]["采"]) / jobs, 4),
            "urban": round((a["live"]["工"] + a["live"]["城"] + a["live"]["公"]) / live, 4),
            "tech": tech.get(k, 0), "prestige": pre[-1] if pre else 0,
            "radicals": round(num(b"population_radicals") / pop, 4), "loyalists": round(num(b"population_loyalists") / pop, 4),
            "waste": round(min(1.0, num(b"building_tax_waste") / income), 4) if income > 0 else 0.0,
            "sol_10y": ago(sol, step, 10), "literacy_10y": ago(lit, step, 10),
        }
    return out


def history(country: dict, date: str) -> dict:
    """游戏为玩家保存了开局以来的曲线，故中途才装史官也能补出全部历史。

    levels：每半年初的 [年, 半年(0/1), GDP, 人口, 生活水准, 识字率]。
    """
    def step(t):
        # sample_rate 以六小时计：28 即每七日一点，4 即每日一点
        r = t.get("sample_rate") if isinstance(t, dict) else None
        n = len(series(t))
        return r / 4 if r in (4, 28) else max(1.0, (days(date) - days("1836.1.1")) / max(1, n - 1))
    trends = [country.get("gdp"), (country.get("pop_statistics") or {}).get("trend_population"),
              country.get("avgsoltrend"), country.get("literacy")]
    now, y0 = days(date), int(date.split(".")[0])

    def at(day):
        return [ago(series(t), step(t), (now - day) / 365) if series(t) else None for t in trends]
    levels = []
    for y in range(1836, y0 + 1):
        for h, md in ((0, "1.1"), (1, "7.1")):
            d = days(f"{y}.{md}")
            if d > now:
                break
            v = at(d)
            if y == 1836 and h == 0:  # 首个记录点可能晚于元旦几天
                v = [series(t)[0] if a is None and series(t) and len(series(t)) * step(t) > now - d - 40 else a for a, t in zip(v, trends)]
            if v[0]:
                levels.append([y, h, *v])
    last = series(trends[0])
    before = at(now - 365)[0]
    return {"levels": levels, "gdp": last[-1] if last else None, "yoy": round(last[-1] / before - 1, 4) if before else None}
