"""把史料整理成简短的文字，供史官（AI）和 MCP 工具使用。"""
from __future__ import annotations

from collections import defaultdict

from . import economy as economy_mod
from . import nation as nation_mod
from . import oath as oath_mod
from . import aftermath, strife
from . import wealth as wealth_mod
from .gamedata import GameData
from .ideology import AXES, AXIS_NAME, describe, years_between
from .store import Game


def state(g: Game, gd: GameData) -> str:
    s, t = g.snapshot(), g.timeline[-1]
    sc, st, b = t["score"], s["stats"], s["budget"]
    gov = "、".join(gd.name(k) for k, v in s["igs"].items() if v["gov"]) or "无"
    lines = [
        f"【{s['player']['name']}，{s['date']}】国体：{gd.name(s['government'])}；主政：{(s['ruler'] or {}).get('name', '不详')}；执政集团：{gov}。",
        f"人口 {st['pop'] / 1e4:,.0f} 万，GDP {(st['gdp'] or 0) / 1e6:,.0f} 百万镑，识字率 {st['literacy'] or 0:.0%}，民生 {st['sol'] or 0:.1f}，"
        f"激进派 {st['radicals'] / max(1, st['pop']):.0%}，效忠派 {st['loyalists'] / max(1, st['pop']):.0%}，有选举权者 {st['voters'] / max(1, st['pop']):.0%}。",
        f"税率{gd.name(b['tax'])}，官俸{gd.name(b['gov_wages'])}，军饷{gd.name(b['mil_wages'])}，每周收 {b['income'] / 1e3:,.0f} 千镑、支 {b['expense'] / 1e3:,.0f} 千镑。",
        "现行法律：" + "；".join(f"{gd.name(l['law'])}（{l['since'].split('.')[0]}）" for l in s["laws"].values()) + "。",
    ]
    if s["enacting"]:
        lines.append(f"正在推行：{gd.name(s['enacting']['law'])}（自 {s['enacting']['since']}）。")
    subj = defaultdict(list)
    for x in s["subjects"].values():
        subj[x["type"]].append(x["name"])
    if subj:
        lines.append("藩属：" + "；".join(f"{gd.name(k)} {len(v)} 国（{'、'.join(v[:5])}{'等' if len(v) > 5 else ''}）" for k, v in subj.items()) + "。")
    if s["treaties"]:
        lines.append("条约对象：" + "、".join(dict.fromkeys(x["with"] for x in s["treaties"].values())) + "。")
    foes = [p["with"] for p in s["pacts"] if p["action"] == "rivalry"]
    if foes:
        lines.append("宿敌：" + "、".join(foes) + "。")
    for p in s["plays"].values():
        lines.append(f"{'战争' if p['war'] else '外交争端'}：{p['initiator']} 对 {p['target']}（{gd.name(p['type'])}），我为{p['role']}。")
    for w in s.get("strife") or []:
        lines.append(strife.digest(w, gd, s["date"]))
        rows = aftermath.log(g, w["key"]) if w["rebel"] else []
        if len(rows) > 1:
            lines += [aftermath.table(rows), aftermath.trend_text(rows)]
    if t.get("nation"):
        lines.append(nation(g, brief=True))
    if s.get("wealth"):
        lines.append(wealth(g, gd, brief=True))
    lines.append(ideology(g, brief=True))
    return "\n".join(lines)


def nation(g: Game, brief=False) -> str:
    n = g.timeline[-1].get("nation")
    if not n:
        return "此局尚无国势数据。"
    s = g.snapshot()
    gr, h = nation_mod.growth(s["history"]), n["hdi"]
    pct = lambda x: "不详" if x is None else f"{x:+.1%}"  # noqa: E731
    out = [f"国势评分 {n['total']:.0f}/100，考课“{n['grade']}”（总分不排世界名次）。"
           + (f"另有发展指数（仿 HDI）{h['value']:.2f}，此指数列 {h['of']} 国中第 {h['rank']}。" if h else "") + f"GDP 比去年同日 {pct(gr['yoy'])}。"
           + "各项（得分/满分，名次）：" + "；".join(f"{k} {i['score']:.1f}/{i['max']:.0f}，{i['value']}，第 {i['rank']}" for k, i in n["items"].items()) + "。"]
    old = (g.near() or {}).get("nation")
    if old:
        out.append(f"较 {old['date']}：总分 {n['total'] - old['total']:+.1f}（{nation_mod.changes_text(old, n, 5) or '各项平稳'}）。")
    if brief:
        return "\n".join(out)
    out += [f"{k}：{i['basis']}。" for k, i in n["items"].items()]
    out.append("历年 GDP 增长率：" + "，".join(f"{y} 年 {pct(r)}" for y, r in gr["years"][-30:]) + "。")
    out.append("近年半年增长率（未折算成年率）：" + "，".join(f"{y} {'下' if i else '上'}半年 {pct(r)}" for y, i, r in gr["halves"][-16:]) + f"。{gr['ytd_year']} 年至今 {pct(gr['ytd'])}。")
    for r in n["rivals"]:
        out.append(f"参照{r['name']}：GDP {nation_mod.money(r['gdp'])}，人均 {r['gdp_pc']:.2f} 镑，识字率 {r['literacy']:.0%}，生活水准 {r['sol']:.1f}，失业率 {r['unemployment']:.1%}，"
                   f"基尼 {r['gini'] or 0:.2f}，工矿就业 {r['industry']:.0%}，城镇 {r['urban']:.0%}，科技 {r['tech']} 项，发展指数 {r['hdi'] or 0:.2f}。")
    return "\n".join(out)


def wealth(g: Game, gd: GameData, brief=False) -> str:
    """钱在谁手里、堆在哪里、谁家在发。"""
    s = g.snapshot()
    w = s.get("wealth")
    if not w:
        return "此局旧档未录财富，下次存档后便有。"
    m, sh, gap = wealth_mod.money, wealth_mod.shares(w), wealth_mod.gap(w)
    out = [f"财富：最富 1% 的人得全国收入 {w['top1'] or 0:.0%}" + (f"，上层人均收入为下层 {gap:,.0f} 倍" if gap else "")
           + f"；投资池（民间闲钱）{m(w['pool'])}，国库现银 {m(w['cash'])}，国债 {m(w['debt'])}。"]
    ph = wealth_mod.phase(w)
    if ph:
        out.append(f"金融（户部模组，数字为衙门奏报，或有迟误）：时处“{wealth_mod.PHASE[ph]}”；"
                   + "，".join(f"{x['name']} {x['text']}（{x['mood']}）" for x in wealth_mod.gauges(w)) + "。")
    if brief:
        return "\n".join(out)
    out.append("三阶层（占人口，占收入，人均周入）：" + "；".join(f"{n} {sh[k][0]:.1%}，{sh[k][1]:.0%}，{sh[k][2]:.3f} 镑" for k, n in wealth_mod.STRATA.items())
               + f"。全国每周工资 {m(w['wages'])}，分红 {m(w['dividends'])}。上层指贵族与资本家。")
    past = g.rich_past()
    if not past:
        out.append("财富自此次起记，尚无旧数可比，不可妄言增减。")
    else:
        p = past["wealth"]
        out.append(f"较 {past['date']}：最富 1% 所得由 {p['top1'] or 0:.1%} 至 {w['top1'] or 0:.1%}；投资池{wealth_mod.change(p['pool'], w['pool'])}，"
                   f"国库{wealth_mod.change(p['cash'], w['cash'])}，国债{wealth_mod.change(p['debt'], w['debt'])}。")
        up, down = wealth_mod.ranking((g.snapshot(past["date"]) or {}).get("wealth"), w)
        for lab, rows in (("名下产业增最多", up), ("减最多", down)):
            if rows:
                out.append(f"{lab}（自 {past['date']}）：" + "；".join(f"{wealth_mod.house(k, gd)} {a} → {b} 级" for k, a, b in rows) + "。")
    top = list(w["holdings"].items())[:6]
    if top:
        out.append("名下产业最多者：" + "；".join(f"{wealth_mod.house(k, gd)} {n} 级" for k, n in top) + "。")
    pts = [t for t in g.timeline if t.get("wealth") and t["wealth"]["top1"] is not None]
    if len(pts) > 2:
        step = max(1, len(pts) // 12)
        out.append("历次最富 1% 所得占比：" + "，".join(f"{t['date']} {t['wealth']['top1']:.0%}" for t in pts[::step]) + "。")
    evs = [e for e in g.search(kind="财富", limit=8)]
    if evs:
        out.append("相关纪事：\n" + events(evs))
    return "\n".join(out)


def _full(date: str, end=False) -> str:
    """“1892”作起点为元旦，作终点为次年元旦；“1892.7”补足日子。"""
    p = [x for x in str(date).split(".") if x.isdigit()]
    if not p:
        return ""
    if len(p) == 1:
        return f"{int(p[0]) + end}.1.1"
    return ".".join((p + ["1"])[:3])


def economy(g: Game, gd: GameData, since="", until="", n=6) -> str:
    """两个时点之间 GDP 为何变化：行业、州、物价。"""
    a0, b0 = _full(since), _full(until, True)
    dates = [t["date"] for t in g.timeline]
    pick = lambda d: min(dates, key=lambda x: abs(years_between(x, d)))  # noqa: E731
    b = pick(b0) if b0 else g.date
    a = pick(a0) if a0 else (g.near(b0 and f"{int(b0.split('.')[0]) - 1}.{b0.split('.', 1)[1]}") or {}).get("date")
    if not a or years_between(a, b) <= 0:
        return f"所问时段没有两份以上的存档记录，无从比较行业账目（现有记录：{dates[0]} 至 {dates[-1]}，共 {len(dates)} 份）。"
    x, y = g.snapshot(a), g.snapshot(b)
    c = economy_mod.compare(x, y)
    if not c:
        return "所问时段的旧档未录行业账目。"
    names = economy_mod.goods_names(y, gd)
    wan = lambda v: f"{v / 1e4:+,.0f} 万镑"  # noqa: E731
    out = [f"{a} 至 {b} 的 GDP 账目：由 {c['gdp'][0] / 1e8:.2f} 亿镑变为 {c['gdp'][1] / 1e8:.2f} 亿镑（{c['gdp'][1] / c['gdp'][0] - 1:+.1%}）。"
           f"按行业重算，变化 {wan(c['delta'])}，其中产量 {wan(c['volume'])}，物价 {wan(c['price'])}。"]
    if a0 and abs(years_between(a, a0)) > .3 or b0 and abs(years_between(b, b0)) > .3:
        out.append("注意：所问时段没有恰好对应的存档，以上只是最接近的两份之间的变化，不能当作该时段本身的缘由。")
    up, down = economy_mod.summary(c, gd, names, n)
    out.append("拉动者：" + ("；".join(up) or "无") + "。")
    out.append("拖累者：" + ("；".join(down) or "无") + "。")
    rows = [r for r in c["states"] if r["region"]]
    for lab, sign in (("增长最多的州", 1), ("下降最多的州", -1)):
        st = [f"{gd.name(r['region'])} {wan(r['delta'])}（{'新得之地' if r['gained'] else '已失之地' if r['lost'] else '主要在' + '、'.join(gd.name(t) for t in r['types'])}）"
              for r in rows if r["delta"] * sign > 0][:5]
        out.append(f"{lab}：" + ("；".join(st) or "无") + "。")
    out.append("影响最大的物价：" + "；".join(f"{names[q['good']]} {q['from']:.0f} → {q['to']:.0f} 镑" for q in c["goods"][:6]) + "。")
    evs = [e for e in g.search(limit=10**6, min_level=2) if years_between(a, e["date"]) >= 0 and years_between(e["date"], b) >= 0]
    if evs:
        out.append("同期要事（只是同时发生，未必是原因）：\n" + events(evs[-12:]))
    return "\n".join(out)


def ideology(g: Game, brief=False) -> str:
    sc = g.timeline[-1]["score"]
    out = [f"意识形态判定：{sc['label']}（把握 {sc['confidence']}%，近似 {sc['second']}）。"
           + "；".join(f"{AXIS_NAME[a]} {sc['axes'][a]:+d}（{describe(a, sc['axes'][a])}）" for a in AXES)
           + f"。言行一致度 {sc['consistency']}/100" + (f"：{sc['hypocrisy']}。" if sc["hypocrisy"] else "。")]
    tr = g.trajectory()
    if tr:
        out.append(f"演变：{tr}。")
    if not brief:
        for a in AXES:
            lay = "，".join(f"{k} {v:+d}" for k, v in sc["layers"][a].items())
            out.append(f"{AXIS_NAME[a]}（-100={AXES[a][0]}，+100={AXES[a][1]}）：{lay}。依据："
                       + "；".join(f"{e['text']}（{e['value']:+d}）" for e in sc["evidence"][a]))
    return "\n".join(out)


def leviathan(g: Game) -> str:
    lv = g.timeline[-1]["leviathan"]
    return "\n".join([lv["portrait"]] + [f"{k} {v}/100：{lv['basis'][k]}" for k, v in lv["parts"].items()])


def oath(g: Game) -> str:
    o = g.oath
    if not o:
        return "君上尚未立誓。"
    v = oath_mod.verdict(o)
    out = [f"誓言“{o['name']}”（{o['sworn']} 立{'，已背弃' if o['status'] != 'active' else ''}）：{o['text']}",
           f"信誉 {o['credit']:.0f}/100，守誓 {v['rate']:.0%}，触红线 {v['breaches']} 次，评为“{v['title']}”。"]
    out += [f"- {b['date']} 触犯“{b['text']}”：{b['fact']}" for b in o["breaches"][-5:]]
    if o.get("drift"):
        out.append("眼下偏离的方向：" + "、".join(o["drift"]) + "。")
    return "\n".join(out)


def events(evs: list[dict]) -> str:
    return "\n".join(f"#{e['id']} {e['date']} [{e['kind']}] {e['text']}" for e in evs) or "无。"


def buildings(g: Game, gd: GameData, region="", building="", limit=40) -> str:
    s = g.snapshot()
    rows = []
    for sid, bs in s["buildings"].items():
        r = gd.name(s["states"][sid]["region"])
        if region and region not in r:
            continue
        for b, (n, gov, fo) in bs.items():
            bn = gd.name(b)
            if building and building not in bn:
                continue
            rows.append((n, f"{r} {bn} {n} 级" + (f"（官办 {gov}）" if gov else "") + (f"（外资 {fo}）" if fo else "")))
    rows.sort(key=lambda x: -x[0])
    return "\n".join(t for _, t in rows[:limit]) or "无此产业。"


def chronicle(recs: list[dict]) -> str:
    return "\n".join(f"{r['date']} {r['role']}：{r['text']}" for r in recs) or "史册尚空。"
