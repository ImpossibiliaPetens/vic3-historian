"""内战：谁挑起、双方主张差在哪、谁进步谁守旧。

存档里，起事之前只有一场政治运动和跟随它的利益集团；起事之后，叛党自成一国，有自己的法律与执政集团。
进步与守旧依游戏给每条法律标的“进步度”判定，不由史官臆断。
"""
from __future__ import annotations

from .gamedata import GameData
from .savefile import NONE_ID, as_list, parse

PLAYS = {"dp_revolution", "dp_secession", "dp_taiping_rebellion", "dp_native_uprising", "dp_hungarian_revolution", "dp_polish_uprising"}
GAP = 25  # 游戏自己也以相差 25 为界，判断两国主张是否相近
SIDES = {"court": "朝廷", "rebel": "叛党"}


# ---------- 读取 ----------
def collect(save, gd: GameData, pid: int, cn, tags: dict, short_date) -> list[dict]:
    plays = {(v.get("initiator"), v.get("target")): (k, v) for k, v in save.entries("diplomatic_plays")
             if v.get("type") in PLAYS and pid in (v.get("initiator"), v.get("target"))}
    found, used = [], set()
    for k, v in save.entries("civil_war"):
        court, rebel = v.get("origin_country"), v.get("uprisen_country", NONE_ID)
        if pid not in (court, rebel):
            continue
        play = plays.get((rebel, court)) or plays.get((court, rebel))
        if rebel != NONE_ID and not play:
            continue  # 战事已了，条目尚未清除
        if play:
            used.add(play[0])
        found.append((f"c{k}", court, rebel, play, v))
    for (rebel, court), play in plays.items():  # 太平天国之类由事件引发的，没有内战条目
        if play[0] not in used:
            found.append((f"p{play[0]}", court, rebel, play, {"type": play[1]["type"].removeprefix("dp_")}))
    if not found:
        return []

    ids = {c for _, a, b, _, _ in found for c in (a, b) if c != NONE_ID}
    profile = {c: _country(save, gd, c, cn, tags, short_date) for c in ids}
    igs = {k: (c, d) for c in ids for k, d in profile[c].pop("_igs").items()}
    moves = {c: profile[c].pop("_moves") for c in ids}
    out = []
    for key, court, rebel, play, v in found:
        me = "court" if pid == court else "rebel"
        mv = next((m for i, m in moves[court].items() if i == v.get("political_movement") or f"c{m['civil_war']}" == key), None)
        r = {"key": key, "type": v.get("type"), "me": me, "progress": round(v.get("progress", 0), 2),
             "movement": mv and mv["name"], "ideology": mv and mv["ideology"], "capital": v.get("capital"),
             "igs": [igs[i][1] for i in as_list(v.get("insurrectionary_igs")) if i in igs],
             "regions": sorted({x["state_region"] for x in as_list(v.get("seceeded_states")) if isinstance(x, dict) and "state_region" in x}),
             "places": len(as_list(v.get("uprising_states"))), "court": profile[court], "rebel": None, "since": None, "war": False}
        if play:
            p = play[1]
            r["rebel"], r["since"], r["war"] = profile[rebel], short_date(p.get("start_date", "")), p.get("war", NONE_ID) != NONE_ID
            ini, tar = as_list(p.get("initiators")), as_list(p.get("targets"))
            first = p.get("initiator") == rebel
            support = {}
            if r["war"]:
                for k, w in save.entries("war_manager"):
                    if k == p["war"]:
                        support = {x["country"]: x.get("war_support") for x in as_list(w.get("war_participants")) if isinstance(x, dict)}
            dead = {x["country"]: sum(n for f, d in x.items() if f.startswith("casualties_") and f.endswith("_by_culture") and isinstance(d, dict)
                                      for n in d.values()) for x in as_list(p.get("casualties")) if isinstance(x, dict)}
            for side, c, friends in (("rebel", rebel, ini if first else tar), ("court", court, tar if first else ini)):
                r[side] = {**r[side], "allies": [cn(i) for i in friends if i != c], "dead": dead.get(c, 0), "support": support.get(c)}
        out.append(r)
    return out


def _country(save, gd, c, cn, tags, short_date) -> dict:
    mark = b"country=%d\n" % c
    mine = lambda sec: [(k, v) for k, v in save.entries(sec, mark) if v.get("country") == c]  # noqa: E731
    v = next((parse(raw.decode("utf-8", "replace")) for k, raw in save.raw_entries("country_manager") if k == c), {})
    ps = v.get("pop_statistics", {})
    raw_igs = mine("interest_groups")
    want = {v.get("ruler")} | {x.get("leader") for _, x in raw_igs}
    people = {k: {"name": person(x, gd, tags.get(c)), "ideology": x.get("ideology")}
              for k, x in ((k, parse(r.decode("utf-8", "replace"))) for k, r in save.raw_entries("character_manager", mark) if k in want)}
    igs = {k: {"ig": x["definition"], "clout": round(x.get("clout", 0), 4), "gov": bool(x.get("in_government")),
               "approval": x.get("approval", 0), "leader": people.get(x.get("leader"))} for k, x in raw_igs}
    gdp = ((v.get("gdp") or {}).get("channels") or {}).get("0", {}).get("values") or [None]
    return {"name": cn(c), "government": v.get("government"), "ruler": people.get(v.get("ruler")),
            "laws": {gd.law_group(x["law"]): {"law": x["law"], "since": short_date(x.get("activation_date", ""))}
                     for _, x in mine("laws") if x.get("active")},
            "gov": sorted((x for x in igs.values() if x["gov"]), key=lambda x: -x["clout"]),
            "pop": sum(ps.get(f"population_{s}_strata", 0) for s in ("lower", "middle", "upper")),
            "soldiers": ps.get("population_military_workforce", 0), "gdp": gdp[-1], "states": len(as_list(v.get("states"))),
            "_igs": igs,
            "_moves": {k: {"name": _movement_key(x), "ideology": x.get("ideology"), "civil_war": x.get("civil_war")}
                       for k, x in mine("political_movement_manager")}}


def _movement_key(v) -> str:
    i = v.get("identity", {})
    return i.get("type", "?") + (f":{i['culture']}" if "culture" in i else "")


def person(v: dict, gd: GameData, tag: str | None) -> str:
    first, last = gd.name(v.get("first_name"), ""), gd.name(v.get("last_name"), "")
    if last == "爱新觉罗":
        return f"{last}·{first}"
    if tag in ("CHI", "JAP", "KOR", "DAI", "TPG") and len(last + first) <= 5:
        return last + first  # 东亚姓名姓在前
    return f"{first}·{last}".strip("·")


# ---------- 比较 ----------
def disputes(w: dict, gd: GameData) -> list[dict]:
    """双方分歧的法律。起事前叛党尚无法律，以其运动最想要的代替。"""
    court, rows = w["court"]["laws"], []
    if w["rebel"]:
        other = {g: l["law"] for g, l in w["rebel"]["laws"].items()}
    else:
        other, by = {}, {}
        for law, st in gd.stances.get(w["ideology"], {}).items():
            by.setdefault(gd.law_group(law), {})[law] = st
        for g, st in by.items():
            now = court.get(g, {}).get("law")
            best = max(st, key=lambda x: (st[x], -abs(gd.progress.get(x, 0) - gd.progress.get(now, 0))))
            if now and st.get(now, 0) < 0 < st[best]:
                other[g] = best
    for g, law in other.items():
        now = court.get(g, {}).get("law")
        if now and now != law:
            rows.append({"group": g, "court": now, "rebel": law, "gap": gd.progress.get(law, 0) - gd.progress.get(now, 0)})
    rows.sort(key=lambda r: -abs(r["gap"]))
    return rows


def leaning(w: dict, gd: GameData) -> tuple[str | None, float]:
    """（进步的一方 court / rebel / None，平均相差多少进步度）"""
    rows = disputes(w, gd)
    m = sum(r["gap"] for r in rows) / len(rows) if rows else 0
    return ("rebel" if m >= GAP else "court" if m <= -GAP else None), abs(m)


def axes_gap(w: dict) -> list[tuple[str, int, int]]:
    """只按法律比较五轴，双方口径相同。"""
    if not w["rebel"]:
        return []
    from .ideology import AXES, law_axes, load_weights
    cfg = load_weights()
    a, b = law_axes(w["court"]["laws"], cfg), law_axes(w["rebel"]["laws"], cfg)
    return [(x, a[x], b[x]) for x in AXES if abs(a[x] - b[x]) >= 8]


def grievance(w: dict, gd: GameData, begin: str | None = None) -> list[dict]:
    """起事前五年内新行的、正犯其忌的法律。"""
    from .ideology import years_between
    begin, st = begin or w["since"], gd.stances.get(w["ideology"], {})
    if not begin:
        return []
    return [l for l in w["court"]["laws"].values()
            if st.get(l["law"], 0) < 0 and l["since"] != "1836.1.1" and 0 <= years_between(l["since"], begin) <= 5]


# ---------- 成文 ----------
def _people(x) -> str:
    return "、".join(x)


def movement(key: str | None, gd: GameData) -> str:
    t, _, c = str(key).partition(":")
    return f"{gd.name(c)}族的{gd.name(t)}" if c else gd.name(t)


def _leader(p, gd) -> str:
    return f"{p['name']}（{gd.name(p['ideology'])}）" if p and p.get("name") else "不详"


def makers(w: dict, gd: GameData) -> str:
    """挑起内战的利益集团，势力最大者居首。"""
    if w["rebel"]:  # 起事后其众已随叛党而去，势力须从叛党一边看
        names = {x["ig"] for x in w["igs"]}
        igs = [x for x in w["rebel"]["gov"] if not names or x["ig"] in names]
        s = [f"{gd.name(x['ig'])}（占叛党势力 {x['clout']:.0%}）" for x in igs]
    else:
        igs = sorted(w["igs"], key=lambda x: -x["clout"])
        s = [f"{gd.name(x['ig'])}（国中势力 {x['clout']:.0%}，对朝廷好感 {x['approval']:+d}）" for x in igs]
    if not s:
        return ""
    return s[0] + ("为首，" + _people(s[1:]) + "相从" if len(s) > 1 else "")


def cause_text(w: dict, gd: GameData, begin=None) -> str:
    g = grievance(w, gd, begin)
    return "此前 " + "、".join(f"{l['since']} 所行《{gd.name(l['law'])}》" for l in g) + "，正犯其忌" if g else ""


def rising_text(w: dict, gd: GameData) -> str:
    r = w["rebel"]
    t = [f"内战：{r['name']}起事" + (f"，都于{gd.name(w['capital'])}" if w["capital"] else "")
         + (f"，{len(w['regions'])} 州从之" if w["regions"] else f"，据 {r['states']} 地" if r["states"] else "")]
    if makers(w, gd):
        t.append("挑起者：" + makers(w, gd))
    if w["movement"]:
        t.append(f"出自{movement(w['movement'], gd)}")
    if cause_text(w, gd):
        t.append(cause_text(w, gd))
    if r["ruler"]:
        t.append(f"叛党奉{_leader(r['ruler'], gd)}为主")
    return "。".join(t) + "。"


def plot_text(w: dict, gd: GameData, date: str) -> str:
    t = ["国中有人图谋起兵" + (f"，出自{movement(w['movement'], gd)}" if w["movement"] else "")]
    if makers(w, gd):
        t.append("主使：" + makers(w, gd))
    d = disputes(w, gd)
    if d:
        t.append("所求：" + "，".join(f"废《{gd.name(x['court'])}》、行《{gd.name(x['rebel'])}》" for x in d[:3]))
    if cause_text(w, gd, date):
        t.append(cause_text(w, gd, date))
    side, _ = leaning(w, gd)
    if side:
        t.append(verdict(w, gd))
    return "。".join(t) + "。"


def verdict(w: dict, gd: GameData) -> str:
    side, m = leaning(w, gd)
    if side is None:
        return "以法度论，两方进步与否相去不远" if disputes(w, gd) else "两方法度相同，所争不在新旧"
    other = "rebel" if side == "court" else "court"
    return f"以法度论，{SIDES[side]}为进步一方，{SIDES[other]}为守旧一方（所争之法平均相差 {m:.0f} 点进步度）"


def quarrel_text(w: dict, gd: GameData) -> str:
    """两派之争：执政者、国体、法度、倾向。"""
    from .ideology import AXIS_NAME, describe
    c, r = w["court"], w["rebel"]
    who = lambda x: _people(gd.name(i["ig"]) for i in x["gov"]) or "无党"  # noqa: E731
    t = [f"两派之争：朝廷由{who(c)}执政，为{gd.name(c['government'])}；叛党由{who(r)}执政，为{gd.name(r['government'])}"]
    d = disputes(w, gd)
    if d:
        t.append("法度分歧：" + "；".join(f"{gd.name(x['group'])}，朝廷行《{gd.name(x['court'])}》，叛党行《{gd.name(x['rebel'])}》" for x in d[:6])
                 + (f"等 {len(d)} 处" if len(d) > 6 else ""))
    ax = axes_gap(w)
    if ax:
        t.append("倾向（朝廷对叛党）：" + "，".join(f"{AXIS_NAME[a]} {x:+d}（{describe(a, x)}）对 {y:+d}（{describe(a, y)}）" for a, x, y in ax))
    t.append(verdict(w, gd))
    aid = [f"助{name}者{_people(w[k].get('allies') or [])}" for k, name in SIDES.items() if w[k].get("allies")]
    return "。".join(t + (["，".join(aid)] if aid else [])) + "。"


def digest(w: dict, gd: GameData, date: str) -> str:
    """给史官看的现状。"""
    if not w["rebel"]:
        return f"【内乱酝酿，进度 {w['progress']:.0%}】" + plot_text(w, gd, date)
    out = [f"【内战进行中，{'已开战' if w['war'] else '尚在对峙'}，自 {w['since']}；玩家为{SIDES[w['me']]}一方】" + rising_text(w, gd), quarrel_text(w, gd)]
    for k, name in SIDES.items():
        x = w[k]
        out.append(f"{name}：人口 {x['pop'] / 1e4:,.0f} 万，在伍 {x['soldiers'] / 1e4:.0f} 万人，阵亡病故 {x.get('dead', 0):,} 人"
                   + (f"，战争支持度 {x['support']:.0f}" if x.get("support") is not None else "") + "。")
    return "\n".join(out)


# ---------- 纪事 ----------
def news(a: dict, b: dict, gd: GameData, ev, told: set | None = None) -> list[dict]:
    """ev 即 events._ev。told 是史册里已记过本末的内战；进行中而未记的，补记一次。"""
    from .snapshot import date_key
    out, d = [], b["date"]
    old, new = {w["key"]: w for w in a.get("strife") or []}, {w["key"]: w for w in b.get("strife") or []}
    for k, w in new.items():
        o = old.get(k)
        if w["rebel"] and (k not in told if told is not None else not (o and o["rebel"])):
            when = w["since"] or d
            tag = "" if date_key(when) > date_key(a["date"]) else "（补记）"
            out.append(ev(when, 3, "内乱", tag + rising_text(w, gd), ["civil_war"]))
            out.append(ev(d, 2, "内乱", quarrel_text(w, gd), ["civil_war_sides"], war=k, progressive=leaning(w, gd)[0]))
            o = w
        elif not w["rebel"] and not o:
            out.append(ev(d, 3, "内乱", plot_text(w, gd, d), ["civil_war"]))
        if w["rebel"]:
            for side, name in SIDES.items() if o["rebel"] else ():
                x, y = set(o[side].get("allies") or []), set(w[side].get("allies") or [])
                if y - x:
                    out.append(ev(d, 2, "内乱", f"{_people(sorted(y - x))}出兵助{name}。", ["civil_war_allies"]))
                if x - y:
                    out.append(ev(d, 2, "内乱", f"{_people(sorted(x - y))}不再助{name}。", ["civil_war_allies"]))
    for k, w in old.items():
        if k not in new:
            out.append(ev(d, 3 if w["rebel"] else 2, "内乱", _ending(w, a, b, gd), ["civil_war_end"]))
    return out


def _ending(w, a, b, gd) -> str:
    if not w["rebel"]:
        return f"{movement(w['movement'], gd)}起兵之谋已息。"
    dead = w["court"].get("dead", 0) + w["rebel"].get("dead", 0)
    held = {v["region"] for v in b["states"].values()}
    back = [r for r in w["regions"] if r in held]
    t = f"内战了结：{w['rebel']['name']}之乱"
    if a["player"]["id"] != b["player"]["id"]:
        t += "，天下易主"
    elif w["regions"]:
        t += f"，从乱 {len(w['regions'])} 州今有 {len(back)} 州在我版图"
    side, _ = leaning(w, gd)
    if side:
        t += f"。{SIDES[side]}为进步一方"
    return t + (f"。上次存档时双方死者已逾 {dead / 1e4:.1f} 万" if dead >= 1000 else "") + "。"
