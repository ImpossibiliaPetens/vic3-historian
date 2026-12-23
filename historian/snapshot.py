"""从存档提取玩家国家的快照（事实层）。快照只存可核对的原始数字，不含任何评价。"""
from __future__ import annotations

from collections import defaultdict

from . import economy, worldstats
from .gamedata import GameData
from .savefile import NONE_ID, SaveError, SaveFile, as_list

SCHEMA = 1
SUBJECT_TYPES = {"puppet", "protectorate", "dominion", "tributary", "vassal", "colony",
                 "personal_union", "chartered_company", "crown_land"}
_DIRECTED = {"embargo", "support_separatism", "damage_relations", "improve_relations"}


def date_key(d: str | None) -> tuple:
    try:
        return tuple(int(x) for x in str(d).split("."))[:3]
    except ValueError:
        return (0,)


def short_date(d) -> str:
    return ".".join(str(d).split(".")[:3])


def _last(trend) -> float | None:
    try:
        return trend["channels"]["0"]["values"][-1]
    except (KeyError, IndexError, TypeError):
        return None


def _series(trend, points=60) -> list:
    """把游戏自带的每周曲线抽稀成若干点，用来画开局至今的走势。"""
    try:
        v = trend["channels"]["0"]["values"]
    except (KeyError, TypeError):
        return []
    step = max(1, len(v) // points)
    return v[::step]


def _sum(v) -> float:
    return round(sum(x for x in as_list(v) if isinstance(x, (int, float))), 2)


def build(save: SaveFile, gd: GameData) -> dict:
    players = [v for _, v in save.entries("player_manager")]
    if not players:
        raise SaveError("存档里没有玩家信息（可能是观察者模式）")
    pid = players[0]["country"]
    mark = b"country=%d\n" % pid

    tags, country_names = {}, {}
    me = None
    for k, raw in save.raw_entries("country_manager"):
        i = raw.find(b'definition="')
        tag = raw[i + 12:raw.find(b'"', i + 12)].decode() if i >= 0 else "?"
        tags[k] = tag
        j = raw.find(b"dynamic_country_name=", 0, 1500)
        dyn = raw[j + 21:raw.find(b"\n", j)].decode().strip('"') if j >= 0 else None
        country_names[k] = gd.name(dyn) if dyn and gd.has(dyn) else gd.name(tag)
        if k == pid:
            from .savefile import parse
            me = parse(raw.decode("utf-8", "replace"))
    if me is None:
        raise SaveError("找不到玩家国家")

    def cn(i):
        return country_names.get(i, "不详") if i != NONE_ID else None

    laws, enacting = {}, None
    for _, v in save.entries("laws", mark):
        if v.get("country") != pid:
            continue
        if v.get("active"):
            laws[gd.law_group(v["law"])] = {"law": v["law"], "since": short_date(v.get("activation_date", ""))}
        if "enactment_start_date" in v:
            enacting = {"law": v["law"], "since": short_date(v["enactment_start_date"]),
                        "setbacks": v.get("setback_count", 0)}

    igs = {}
    for _, v in save.entries("interest_groups", mark):
        if v.get("country") == pid:
            igs[v["definition"]] = {
                "clout": round(v.get("clout", 0), 4), "gov": bool(v.get("in_government")),
                "approval": v.get("approval", 0)}

    states = {}
    for k, v in save.entries("states", mark):
        if v.get("country") != pid:
            continue
        ps = v.get("pop_statistics", {})
        pop = sum(ps.get(f"population_{s}_strata", 0) for s in ("lower", "middle", "upper"))
        states[k] = {"region": v.get("region"), "inc": v.get("incorporation", 0), "pop": pop}

    # 建筑与所有权：owners 指向所有权条目，identity 为国家即官办
    bmap = {}
    for k, raw in save.raw_entries("building_manager"):
        i = raw.find(b"\tstate=")
        if i < 0:
            continue
        sid = int(raw[i + 7:raw.find(b"\n", i)])
        if sid not in states:
            continue
        bi = raw.find(b"\tbuilding=")
        li = raw.find(b"\tlevels=")
        bmap[k] = (sid, raw[bi + 10:raw.find(b"\n", bi)].decode(),
                   int(raw[li + 8:raw.find(b"\n", li)]) if li >= 0 else 0)
    gov, foreign = defaultdict(int), defaultdict(int)
    for _, v in save.entries("building_ownership_manager"):
        b = v.get("building")
        if b in bmap:
            owner = v.get("identity", {}).get("country")
            if owner == pid:
                gov[b] += v.get("levels", 0)
            elif owner is not None:
                foreign[b] += v.get("levels", 0)
    buildings: dict = defaultdict(dict)
    for k, (sid, typ, lv) in bmap.items():
        if lv:
            cur = buildings[sid].setdefault(typ, [0, 0, 0])  # 总级数、官办、外资
            cur[0] += lv
            cur[1] += min(gov[k], lv)
            cur[2] += foreign[k]

    queue = [{"building": q.get("type"), "region": states.get(q.get("state"), {}).get("region")}
             for q in as_list((me.get("government_queue") or {}).get("construction_elements"))
             if isinstance(q, dict)]

    institutions = {v["institution"]: v.get("investment", 0)
                    for _, v in save.entries("institutions", mark) if v.get("country") == pid}
    decrees = sorted(f"{v['type']}@{states[v['state']]['region']}"
                     for _, v in save.entries("decree_manager", b"owner=%d\n" % pid)
                     if v.get("owner") == pid and v.get("state") in states)
    movements = {}
    for _, v in save.entries("political_movement_manager", mark):
        if v.get("country") == pid:
            ident = v.get("identity", {})
            key = ident.get("type", "?") + (f":{ident['culture']}" if "culture" in ident else "")
            movements[key] = {"type": ident.get("type"), "radicalism": round(v.get("radicalism", 0), 3),
                              "since": short_date(v.get("start_date", ""))}
    companies = sorted(v["company_type"] for _, v in save.entries("companies", mark) if v.get("country") == pid)
    techs = []
    for _, v in save.entries("technology", mark):
        if v.get("country") == pid:
            techs = as_list(v.get("acquired_technologies"))

    # 外交
    articles = defaultdict(list)
    treaties = {}
    for k, v in save.entries("treaty_manager"):
        if pid in (v.get("first_country"), v.get("second_country")) and not v.get("dead"):
            other = v["second_country"] if v["first_country"] == pid else v["first_country"]
            treaties[k] = {"with": cn(other), "since": short_date(v.get("entered_into_force_on", ""))}
    for _, v in save.entries("treaty_article_manager"):
        if v.get("treaty") in treaties:
            who = "我方" if v.get("source_country") == pid else ("对方" if v.get("source_country") != NONE_ID else "双方")
            articles[v["treaty"]].append(f"{who}:{v['article']}")
    for k in treaties:
        treaties[k]["articles"] = sorted(articles[k])

    subjects, overlord, pacts = {}, None, []
    for _, v in save.entries("pacts", b"=%d\n" % pid):
        t = v.get("targets", {})
        a, b, act = t.get("first"), t.get("second"), v.get("action")
        if pid not in (a, b):
            continue
        if act in SUBJECT_TYPES:
            if a == pid:
                subjects[str(b)] = {"name": cn(b), "type": act, "since": short_date(v.get("start_date", "")),
                                    "liberty": round(v.get("liberty_desire", 0), 1)}
            else:
                overlord = {"name": cn(a), "type": act}
        elif act in _DIRECTED and a != pid:
            continue
        else:
            pacts.append({"with": cn(b if a == pid else a), "action": act, "since": short_date(v.get("start_date", ""))})

    plays = {}
    for k, v in save.entries("diplomatic_plays"):
        inv = as_list(v.get("involved"))
        if pid not in inv:
            continue
        role = ("发起方" if v.get("initiator") == pid else "目标" if v.get("target") == pid else
                "进攻方盟友" if pid in as_list(v.get("initiators")) else
                "防守方盟友" if pid in as_list(v.get("targets")) else "旁观")
        if role == "旁观":
            continue
        plays[str(k)] = {"type": v.get("type"), "role": role, "initiator": cn(v.get("initiator")),
                         "target": cn(v.get("target")), "since": short_date(v.get("start_date", "")),
                         "war": v.get("war", NONE_ID) != NONE_ID}

    suppressing = sum(1 for _, v in save.entries("journal_entry_manager", b"je_ig_suppression")
                      if v.get("country") == pid and v.get("active"))
    civil_wars = [{"type": v.get("type"), "progress": round(v.get("progress", 0), 2)}
                  for _, v in save.entries("civil_war") if v.get("origin_country") == pid]

    bloc = None
    for _, v in save.entries("power_bloc_manager"):
        if v.get("leader") == pid:
            bloc = {"identity": v.get("identity"), "principles": as_list(v.get("principles")),
                    "founded": short_date(v.get("founding_date", ""))}

    ruler = None
    for k, v in save.entries("character_manager", mark):
        if k == me.get("ruler"):
            first, last = gd.name(v.get("first_name"), ""), gd.name(v.get("last_name"), "")
            if last == "爱新觉罗":
                full = f"{last}·{first}"
            elif tags[pid] in ("CHI", "JAP", "KOR", "DAI") and len(last + first) <= 5:
                full = last + first  # 东亚姓名姓在前
            else:
                full = f"{first}·{last}".strip("·")
            ruler = {"id": k, "name": full,
                     "ideology": v.get("ideology")}

    ps = me.get("pop_statistics", {})
    budget = me.get("budget", {})
    pop = {s: ps.get(f"population_{s}_strata", 0) for s in ("lower", "middle", "upper")}
    total = sum(pop.values())
    dead_moves = sorted(short_date(x[1]) for x in as_list(me.get("movement_defeat_dates")) if isinstance(x, list))

    return {
        "schema": SCHEMA,
        "playthrough": save.head("playthrough_id"),
        "date": short_date(save.head("date")),
        "version": (save.block("meta_data") or {}).get("version"),
        "player": {"id": pid, "tag": tags[pid], "name": cn(pid), "user": players[0].get("user")},
        "government": me.get("government"), "ruler": ruler,
        "capital": states.get(me.get("capital"), {}).get("region"),
        "laws": laws, "enacting": enacting, "igs": igs,
        "stats": {
            "gdp": _last(me.get("gdp")), "literacy": _last(me.get("literacy")),
            "sol": _last(me.get("avgsoltrend")), "prestige": _last(me.get("prestige")),
            "pop": total, "pop_lower": pop["lower"], "pop_middle": pop["middle"], "pop_upper": pop["upper"],
            "radicals": ps.get("population_radicals", 0), "loyalists": ps.get("population_loyalists", 0),
            "voters": ps.get("population_eligible_voters", 0),
            "unemployed": ps.get("population_unemployed_workforce", 0),
            "workforce": ps.get("population_salaried_workforce", 0),
            "soldiers": ps.get("population_military_workforce", 0),
            "primary_pop": ps.get("primary_cultures_population", 0),
        },
        "series": {k: _series(me.get(s)) for k, s in
                   (("gdp", "gdp"), ("literacy", "literacy"), ("sol", "avgsoltrend"))},
        "history": worldstats.history(me, short_date(save.head("date"))),
        "world": worldstats.collect(save, gd, country_names, pid),
        "economy": economy.collect(save, gd, states, pid),
        "budget": {"income": _sum(budget.get("weekly_income")), "expense": _sum(budget.get("weekly_expenses")),
                   "money": budget.get("money"), "tax": me.get("tax_level", "medium"),
                   "gov_wages": me.get("salaries", "medium"), "mil_wages": me.get("mil_salaries", "medium")},
        "subsidized": sorted(as_list(me.get("always_subsidize"))),
        "states": {str(k): v for k, v in states.items()},
        "buildings": {str(k): v for k, v in buildings.items()},
        "queue": queue, "institutions": institutions, "decrees": decrees, "movements": movements,
        "companies": companies, "techs": techs,
        "treaties": {str(k): v for k, v in treaties.items()}, "subjects": subjects, "overlord": overlord,
        "pacts": pacts, "plays": plays, "civil_wars": civil_wars, "suppressing": suppressing, "bloc": bloc,
        "last_civil_war": short_date(me["last_civil_war_date"]) if me.get("last_civil_war_date") else None,
        "movement_defeats": dead_moves,
    }
