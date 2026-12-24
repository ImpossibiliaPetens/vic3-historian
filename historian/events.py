"""对比两份快照，生成事件（起居注的事实来源）。

事件分三级：3 大事（会惊动史官），2 要事，1 常事（只默默记录）。
tags 供意识形态打分和誓言红线使用。
"""
from __future__ import annotations

from collections import defaultdict

from . import strife
from .gamedata import GameData
from .snapshot import date_key

# 不算“开工厂”的建筑：机关、军营、自给经济、自动生成的地产与总部
NON_INDUSTRY = ("building_subsistence", "building_company_", "building_manor_house", "building_financial_district",
                "building_urban_center", "building_trade_center")
STATE_NATURE = {"building_government_administration", "building_barrack", "building_army_logistics_center",
                "building_naval_administration", "building_naval_base", "building_naval_logistics_center",
                "building_construction_sector", "building_university", "building_conscription_center"}
TAX_ORDER = ["very_low", "low", "medium", "high", "very_high"]
AGGRESSIVE = ("dp_conquer", "dp_annex", "dp_open_market", "dp_take_treaty_port", "dp_make_", "dp_transfer_subject",
              "dp_regime_change", "dp_reduce_autonomy", "dp_unify_", "dp_leadership_", "dp_humiliation",
              "dp_give_foreign_investment_rights")


def is_industry(b: str) -> bool:
    return not b.startswith(NON_INDUSTRY) and b not in STATE_NATURE


def _ev(date, level, kind, text, tags=(), **data):
    return {"date": date, "level": level, "kind": kind, "text": text, "tags": list(tags), "data": data}


def names_list(items, limit=5, unit="处") -> str:
    items = list(items)
    return "、".join(items[:limit]) + (f"等 {len(items)} {unit}" if len(items) > limit else "")


def founding(s: dict, gd: GameData) -> list[dict]:
    """第一次见到这局游戏时，根据存档里留存的日期补记前史。"""
    out = []
    for group, l in s["laws"].items():
        if l["since"] != "1836.1.1":
            out.append(_ev(l["since"], 2, "法律", f"行《{gd.name(l['law'])}》（{gd.name(group)}），沿用至今。",
                           [f"law:{l['law']}"], law=l["law"], group=group))
    by = defaultdict(list)
    for x in s["subjects"].values():
        by[(x["since"], x["type"])].append(x["name"])
    for (d, t), who in by.items():
        if d != "1836.1.1":
            out.append(_ev(d, 2, "外交", f"{names_list(who, unit='国')}成为我国{gd.name(t)}。", ["subject_gained"], count=len(who)))
    for t in s["treaties"].values():
        out.append(_ev(t["since"], 1, "外交", f"与{t['with']}缔约：{_articles(t, gd)}。", ["treaty"]))
    if s["bloc"]:
        out.append(_ev(s["bloc"]["founded"], 2, "外交", f"创立国家集团，宗旨为{gd.name(s['bloc']['identity'])}。", ["bloc"]))
    for d in s["movement_defeats"]:
        out.append(_ev(d, 3, "内乱", "一场政治运动起兵失败，被朝廷平定。", ["revolt_crushed"]))
    if s["last_civil_war"] and s["last_civil_war"] not in s["movement_defeats"]:
        out.append(_ev(s["last_civil_war"], 3, "内乱", "国中内战。", ["civil_war"]))
    out += strife.news({"date": s["date"], "strife": []}, s, gd, _ev)
    out.sort(key=lambda e: date_key(e["date"]))
    for e in out:
        e["text"] = "（追记）" + e["text"]
        e["tags"].append("retro")
    return out


def _articles(t, gd) -> str:
    parts = []
    for a in t["articles"]:
        who, art = a.split(":", 1)
        parts.append(f"{who}{gd.name(art)}")
    return "、".join(dict.fromkeys(parts)) or "条款不详"


def diff(a: dict, b: dict, gd: GameData, marks: dict | None = None, told: set | None = None) -> list[dict]:
    """marks 记着缓变数值上次见诸记载时的水平，存档再勤也不会漏掉慢慢累积的变化。"""
    out: list[dict] = []
    d = b["date"]

    # 法律
    for g, nl in b["laws"].items():
        ol = a["laws"].get(g)
        if ol and ol["law"] != nl["law"]:
            when = nl["since"] if date_key(nl["since"]) > date_key(a["date"]) else d
            out.append(_ev(when, 3, "法律", f"废《{gd.name(ol['law'])}》，行《{gd.name(nl['law'])}》（{gd.name(g)}）。",
                           [f"law:{nl['law']}", "law_change"], group=g, old=ol["law"], new=nl["law"]))
    ea, eb = a["enacting"], b["enacting"]
    if eb and (not ea or ea["law"] != eb["law"]):
        out.append(_ev(eb["since"] if date_key(eb["since"]) > date_key(a["date"]) else d, 2, "法律",
                       f"朝议推行《{gd.name(eb['law'])}》。", ["law_proposed"], law=eb["law"]))
    if ea and not eb and all(l["law"] != ea["law"] for l in b["laws"].values()):
        out.append(_ev(d, 2, "法律", f"《{gd.name(ea['law'])}》之议作罢。", ["law_abandoned"], law=ea["law"]))

    # 政体与执政
    if a["government"] != b["government"]:
        out.append(_ev(d, 3, "政体", f"国体由{gd.name(a['government'])}改为{gd.name(b['government'])}。", ["regime_change"]))
    ra, rb = a.get("ruler") or {}, b.get("ruler") or {}
    if ra.get("id") != rb.get("id") and rb:
        out.append(_ev(d, 3, "政体", f"{rb.get('name')}继{ra.get('name', '前任')}主政。", ["ruler_change"]))
    ga = {k for k, v in a["igs"].items() if v["gov"]}
    gb = {k for k, v in b["igs"].items() if v["gov"]}
    if ga != gb:
        t = []
        if gb - ga:
            t.append("、".join(gd.name(x) for x in sorted(gb - ga)) + "入阁")
        if ga - gb:
            t.append("、".join(gd.name(x) for x in sorted(ga - gb)) + "去位")
        out.append(_ev(d, 2, "政体", "，".join(t) + "。", ["cabinet"], joined=sorted(gb - ga), left=sorted(ga - gb)))

    out += _buildings(a, b, gd)

    # 财政
    ba, bb = a["budget"], b["budget"]
    for key, label in (("tax", "税率"), ("gov_wages", "官俸"), ("mil_wages", "军饷")):
        if ba[key] != bb[key] and ba[key] in TAX_ORDER and bb[key] in TAX_ORDER:
            up = TAX_ORDER.index(bb[key]) > TAX_ORDER.index(ba[key])
            out.append(_ev(d, 2 if key == "tax" else 1, "财政",
                           f"{'提高' if up else '降低'}{label}：{gd.name(ba[key])}→{gd.name(bb[key])}。",
                           [f"{key}_{'up' if up else 'down'}"]))
    for x in sorted(set(b["subsidized"]) - set(a["subsidized"])):
        out.append(_ev(d, 1, "财政", f"朝廷补贴{gd.name(x)}。", ["subsidy"]))

    # 机构、政令、公司、科技
    for i in sorted(set(a["institutions"]) | set(b["institutions"])):
        x, y = a["institutions"].get(i, 0), b["institutions"].get(i, 0)
        if x != y:
            out.append(_ev(d, 1, "内政", f"{gd.name(i)}投入由 {x} 级{'增' if y > x else '减'}至 {y} 级。",
                           [f"{i}_{'up' if y > x else 'down'}"]))
    new_dec = defaultdict(list)
    for x in set(b["decrees"]) - set(a["decrees"]):
        t, r = x.split("@")
        new_dec[t].append(gd.name(r))
    for t, rs in sorted(new_dec.items()):
        violent = t == "decree_violent_suppression"
        out.append(_ev(d, 3 if violent else 1, "内政", f"于{names_list(sorted(rs))}颁“{gd.name(t)}”令。",
                       ["violent_suppression"] if violent else ["decree"]))
    if b.get("suppressing", 0) > a.get("suppressing", 0):
        out.append(_ev(d, 3, "内政", "朝廷着手打压在野势力。", ["ig_suppression"]))
    for x in sorted(set(b["companies"]) - set(a["companies"])):
        out.append(_ev(d, 2, "经济", f"特许设立{gd.name(x)}。", ["company"]))
    for x in sorted(set(a["companies"]) - set(b["companies"])):
        out.append(_ev(d, 2, "经济", f"{gd.name(x)}裁撤。", ["company_closed"]))
    nt = [gd.name(t) for t in b["techs"] if t not in set(a["techs"])]
    if nt:
        out.append(_ev(d, 1, "科技", f"新得技术：{'、'.join(nt)}。", ["tech"]))

    out += _diplomacy(a, b, gd)
    out += strife.news(a, b, gd, _ev, told)
    out += _unrest(a, b, gd, {} if marks is None else marks)
    out.sort(key=lambda e: date_key(e["date"]))
    return out


def _totals(s):
    t = defaultdict(lambda: [0, 0])
    for v in s["buildings"].values():
        for k, (n, g, _) in v.items():
            t[k][0] += n
            t[k][1] += g
    return t


def _buildings(a, b, gd):
    out, d = [], b["date"]
    region = {k: gd.name(v["region"]) for k, v in {**a["states"], **b["states"]}.items()}
    pub, priv = defaultdict(list), defaultdict(int)
    sold = bought = 0
    for sid in set(a["buildings"]) & set(b["buildings"]) | (set(b["buildings"]) & set(a["states"])):
        olds, news = a["buildings"].get(sid, {}), b["buildings"].get(sid, {})
        for typ in set(olds) | set(news):
            if typ.startswith(NON_INDUSTRY):
                continue
            n0, g0, _ = olds.get(typ, [0, 0, 0])
            n1, g1, _ = news.get(typ, [0, 0, 0])
            dn, dg = n1 - n0, g1 - g0
            if dn > 0:
                p = max(0, min(dg, dn))
                if p:
                    pub[typ].append((p, region.get(sid, "?"), n0 == 0))
                if dn - p:
                    priv[typ] += dn - p
            # 总数没增加、官办份额却变了：国有化或出售
            if is_industry(typ):
                shift = dg - max(0, min(dg, dn)) if dn > 0 else dg - dn if dg > 0 else 0
                if dn >= 0 and dg < 0:
                    sold += -dg
                elif shift > 0:
                    bought += shift
    for typ, items in sorted(pub.items(), key=lambda x: -sum(i[0] for i in x[1])):
        items.sort(reverse=True)
        total = sum(i[0] for i in items)
        where = names_list([f"{r}{'新设' if new else '增'} {n} 级" for n, r, new in items], 6)
        ind = is_industry(typ)
        out.append(_ev(d, 1, "营造", f"官办{gd.name(typ)}：{where}。",
                       ["state_build"] if ind else ["admin_build"], building=typ, levels=total,
                       states=[[r, n] for n, r, _ in items]))
    if priv:
        top = sorted(priv.items(), key=lambda x: -x[1])
        out.append(_ev(d, 1, "营造", f"民间共增设 {sum(priv.values())} 级产业，"
                       + "、".join(f"{gd.name(t)} {n} 级" for t, n in top[:4]) + "居前。",
                       ["private_build"], levels=sum(priv.values())))
    if sold >= 5:
        out.append(_ev(d, 2, "经济", f"官产 {sold} 级售予民间。", ["privatize"], levels=sold))
    if bought >= 5:
        out.append(_ev(d, 2, "经济", f"民产 {bought} 级收归国有。", ["nationalize"], levels=bought))
    ta, tb = _totals(a), _totals(b)
    lost = [(ta[t][0] - tb[t][0], t) for t in ta if is_industry(t) and ta[t][0] - tb[t][0] >= 5]
    for n, t in sorted(lost, reverse=True)[:3]:
        out.append(_ev(d, 1, "营造", f"{gd.name(t)}净减 {n} 级。", ["downsize"]))
    return out


def _diplomacy(a, b, gd):
    out, d = [], b["date"]
    after = lambda x: x if date_key(x) > date_key(a["date"]) else d  # noqa: E731
    for k in b["treaties"].keys() - a["treaties"].keys():
        t = b["treaties"][k]
        out.append(_ev(after(t["since"]), 2, "外交", f"与{t['with']}缔约：{_articles(t, gd)}。", ["treaty"]))
    for k in a["treaties"].keys() - b["treaties"].keys():
        out.append(_ev(d, 2, "外交", f"与{a['treaties'][k]['with']}之约终止。", ["treaty_end"]))

    gained, lost = defaultdict(list), []
    for k, x in b["subjects"].items():
        o = a["subjects"].get(k)
        if not o:
            gained[(after(x["since"]), x["type"])].append(x["name"])
        elif o["type"] != x["type"]:
            out.append(_ev(d, 2, "外交", f"{x['name']}由{gd.name(o['type'])}改为{gd.name(x['type'])}。", ["subject_changed"]))
    lost = [x["name"] for k, x in a["subjects"].items() if k not in b["subjects"]]
    for (when, t), who in gained.items():
        out.append(_ev(when, 3, "外交", f"{names_list(who, unit='国')}成为我国{gd.name(t)}。", ["subject_gained"], count=len(who)))
    if lost:
        out.append(_ev(d, 2, "外交", f"{names_list(lost, unit='国')}不复为我藩属。", ["subject_lost"], count=len(lost)))
    if (a["overlord"] or {}).get("name") != (b["overlord"] or {}).get("name"):
        out.append(_ev(d, 3, "外交", f"我国沦为{b['overlord']['name']}之{gd.name(b['overlord']['type'])}。"
                       if b["overlord"] else f"我国脱离{a['overlord']['name']}而自立。", ["overlord_change"]))

    key = lambda p: (p["with"], p["action"])  # noqa: E731
    pa, pb = {key(p): p for p in a["pacts"]}, {key(p): p for p in b["pacts"]}
    for k in pb.keys() - pa.keys():
        out.append(_ev(after(pb[k]["since"]), 2 if k[1] in ("rivalry", "embargo") else 1, "外交",
                       f"对{k[0]}：{gd.name(k[1])}。", [f"pact:{k[1]}"]))
    for k in pa.keys() - pb.keys():
        out.append(_ev(d, 1, "外交", f"对{k[0]}的“{gd.name(k[1])}”已止。", ["pact_end"]))

    for k, p in b["plays"].items():
        o = a["plays"].get(k)
        civil = p["type"] in strife.PLAYS and p["role"] in ("发起方", "目标")  # 起事本末由 strife 记
        if not o and not civil:
            tags = ["play"]
            if p["role"] == "发起方":
                tags.append("play_started")
                if str(p["type"]).startswith(AGGRESSIVE):
                    tags.append("aggression")
                text = f"我国向{p['target']}发难，所求为“{gd.name(p['type'])}”。"
            elif p["role"] == "目标":
                text = f"{p['initiator']}向我国发难，所求为“{gd.name(p['type'])}”。"
            else:
                text = f"我国以{p['role']}身份卷入{p['initiator']}与{p['target']}之争（{gd.name(p['type'])}）。"
            out.append(_ev(after(p["since"]), 3, "外交", text, tags))
        if p["war"] and not (o and o["war"]):
            out.append(_ev(d, 3, "战争", f"战端既开：{p['initiator']}与{p['target']}交战，我为{p['role']}。",
                           ["war"] + (["war_offensive"] if p["role"] in ("发起方", "进攻方盟友") and not civil else [])))
    for k, p in a["plays"].items():
        if k not in b["plays"] and not (p["type"] in strife.PLAYS and p["role"] in ("发起方", "目标") and "strife" in a):
            out.append(_ev(d, 3 if p["war"] else 2, "战争" if p["war"] else "外交",
                           f"与{p['initiator'] if p['role'] != '发起方' else p['target']}之{'战事' if p['war'] else '争端'}了结。",
                           ["peace"]))

    ra = {v["region"] for v in a["states"].values()}
    rb = {v["region"] for v in b["states"].values()}
    if rb - ra:
        out.append(_ev(d, 3, "疆域", f"得地：{names_list(sorted(gd.name(x) for x in rb - ra))}。", ["land_gained"], count=len(rb - ra)))
    if ra - rb:
        out.append(_ev(d, 3, "疆域", f"失地：{names_list(sorted(gd.name(x) for x in ra - rb))}。", ["land_lost"], count=len(ra - rb)))
    ba, bb = a["bloc"], b["bloc"]
    if bb and not ba:
        out.append(_ev(d, 3, "外交", f"创立国家集团，宗旨为{gd.name(bb['identity'])}。", ["bloc"]))
    elif bb and ba and set(bb["principles"]) - set(ba["principles"]):
        out.append(_ev(d, 1, "外交", "集团新立原则："
                       + "、".join(gd.name(x) for x in sorted(set(bb["principles"]) - set(ba["principles"]))) + "。", ["bloc"]))
    return out


def _unrest(a, b, gd, marks):
    out, d = [], b["date"]
    for k in b["movements"].keys() - a["movements"].keys():
        out.append(_ev(b["movements"][k]["since"], 1, "民情", f"{_movement(k, gd)}兴起。", ["movement"]))
    for k in a["movements"].keys() & b["movements"].keys():
        x, y = a["movements"][k]["radicalism"], b["movements"][k]["radicalism"]
        if x < 0.5 <= y:
            out.append(_ev(d, 2, "民情", f"{_movement(k, gd)}日趋激进，有作乱之虞。", ["movement_radical"]))
    for x in b["movement_defeats"]:
        if x not in a["movement_defeats"]:
            out.append(_ev(x, 3, "内乱", "一场政治运动起兵失败，被朝廷平定。", ["revolt_crushed"]))
    sb = b["stats"]
    rb = sb["radicals"] / max(1, sb["pop"])
    _, ra = marks.setdefault("radicals", [a["date"], a["stats"]["radicals"] / max(1, a["stats"]["pop"])])
    _, s0 = marks.setdefault("sol", [a["date"], a["stats"]["sol"]])
    if abs(rb - ra) >= 0.03:
        out.append(_ev(d, 2, "民情", f"激进派由人口的 {ra:.1%} {'升' if rb > ra else '降'}至 {rb:.1%}。",
                       ["radicals_up" if rb > ra else "radicals_down"]))
        marks["radicals"] = [d, rb]
    if abs(sb["sol"] - s0) >= 0.5:
        out.append(_ev(d, 1, "民情", f"民生水准由 {s0:.1f} {'升' if sb['sol'] > s0 else '降'}至 {sb['sol']:.1f}。",
                       ["sol_up" if sb["sol"] > s0 else "sol_down"]))
        marks["sol"] = [d, sb["sol"]]
    return out


def _movement(key: str, gd) -> str:
    t, _, c = key.partition(":")
    return f"{gd.name(c)}族的{gd.name(t)}" if c else gd.name(t)
