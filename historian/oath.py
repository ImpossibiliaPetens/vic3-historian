"""宣誓模式：开局立誓，触碰红线扣信誉，方向偏离按年扣信誉。"""
from __future__ import annotations

import json

from . import paths
from .events import _ev
from .ideology import AXES, years_between

RED_COST = 25
DRIFT_PER_YEAR = 4
REDEEM_PER_YEAR = 1
RULES = {"no_tag": ("tags",), "law_not": ("laws",), "law_any": ("laws",), "axis_min": ("axis", "value"),
         "axis_max": ("axis", "value"), "stat_max": ("stat", "value"), "stat_min": ("stat", "value")}
STATS = {"state_share", "literacy", "sol"}


def presets() -> list[dict]:
    return json.loads((paths.CONFIG_DIR / "oaths.json").read_text(encoding="utf-8"))


def valid_rule(r, laws: set[str], tags: set[str]) -> bool:
    """自拟誓言的条款由 AI 翻译而来，这里逐条核对，只接受认识的规则。"""
    if not isinstance(r, dict) or r.get("type") not in RULES or not isinstance(r.get("text"), str):
        return False
    if any(k not in r for k in RULES[r["type"]]):
        return False
    if "laws" in r and not (isinstance(r["laws"], list) and r["laws"] and set(r["laws"]) <= laws):
        return False
    if "tags" in r and not (isinstance(r["tags"], list) and r["tags"] and set(r["tags"]) <= tags):
        return False
    if "axis" in r and r["axis"] not in AXES:
        return False
    if "stat" in r and r["stat"] not in STATS:
        return False
    return "value" not in r or isinstance(r["value"], (int, float))


def swear(oath: dict, date: str) -> dict:
    return {"id": oath["id"], "name": oath["name"], "text": oath["text"], "red": oath["red"], "aim": oath["aim"],
            "sworn": date, "credit": 100, "kept_years": 0.0, "total_years": 0.0, "breaches": [], "status": "active",
            "checked": date}


def _hit(r: dict, s: dict, sc: dict) -> bool:
    """规则是否得到满足。"""
    laws = {l["law"] for l in s["laws"].values()}
    t = r["type"]
    if t == "law_not":
        return not laws & set(r["laws"])
    if t == "law_any":
        return bool(laws & set(r["laws"]))
    if t in ("axis_min", "axis_max"):
        v = sc["axes"][r["axis"]]
    elif t in ("stat_min", "stat_max"):
        v = sc["state_share"] if r["stat"] == "state_share" else s["stats"].get(r["stat"])
        if v is None:
            return True
    else:
        return True
    return v >= r["value"] if t.endswith("min") else v <= r["value"]


def drifting(oath: dict, s: dict, sc: dict) -> list[str]:
    return [r["text"] for r in oath["aim"] if not _hit(r, s, sc)]


def check(oath: dict, s: dict, sc: dict, new_events: list[dict]) -> list[dict]:
    """就地更新誓言状态，返回新产生的“背誓”事件。"""
    if not oath or oath["status"] != "active":
        return []
    out = []
    active = {b["text"] for b in oath["breaches"] if b.get("standing")}
    for r in oath["red"]:
        if r["type"] == "no_tag":
            for e in new_events:
                if set(r["tags"]) & set(e["tags"]) and "retro" not in e["tags"] and years_between(oath["sworn"], e["date"]) >= 0:
                    out.append(_breach(oath, e["date"], r["text"], e["text"], False))
        else:
            ok = _hit(r, s, sc)
            if not ok and r["text"] not in active:
                out.append(_breach(oath, s["date"], r["text"], "法度如此", True))
            if ok:
                for b in oath["breaches"]:
                    if b["text"] == r["text"]:
                        b["standing"] = False
    dt = max(0.0, years_between(oath["checked"], s["date"]))
    drift = oath["drift"] = drifting(oath, s, sc)
    oath["total_years"] = round(oath["total_years"] + dt, 2)
    if drift:
        oath["credit"] -= DRIFT_PER_YEAR * dt * len(drift) / max(1, len(oath["aim"]))
    elif not out:
        oath["credit"] += REDEEM_PER_YEAR * dt
        oath["kept_years"] = round(oath["kept_years"] + dt, 2)
    oath["credit"] = round(max(0, min(100, oath["credit"])), 1)
    oath["checked"] = s["date"]
    return out


def _breach(oath, date, rule, fact, standing):
    oath["credit"] = max(0, oath["credit"] - RED_COST)
    oath["breaches"].append({"date": date, "text": rule, "fact": fact, "standing": standing})
    return _ev(date, 3, "誓言", f"触犯“{oath['name']}”之誓：{rule}。", ["oath_breach"], fact=fact)


def renounce(oath: dict, date: str) -> dict:
    oath["status"] = "renounced"
    oath["ended"] = date
    return _ev(date, 3, "誓言", f"公开背弃“{oath['name']}”之誓。", ["oath_renounced"])


def verdict(oath: dict) -> dict:
    y = oath["total_years"]
    rate = oath["kept_years"] / y if y else 1.0
    n = len(oath["breaches"])
    if oath["status"] == "renounced":
        title = "公然背誓者" if y < 10 else "半途易帜者"
    elif n == 0 and y < 1:
        title = "初立此誓"
    elif n == 0 and rate >= 0.9:
        title = "至死不渝者"
    elif oath["credit"] >= 70 and rate >= 0.6:
        title = "大体守诺者"
    elif oath["credit"] >= 35:
        title = "权宜行事者"
    else:
        title = "口是心非者"
    return {"title": title, "rate": round(rate, 2), "breaches": n, "years": round(y, 1), "credit": oath["credit"]}
