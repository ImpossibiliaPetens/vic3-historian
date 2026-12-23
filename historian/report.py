"""把一局游戏的史册导出为单个网页文件，离线可看。"""
from __future__ import annotations

import html
import re

from . import nation as nation_mod
from . import oath as oath_mod
from .gamedata import GameData
from .ideology import AXES, AXIS_NAME
from .snapshot import date_key
from .store import Game

CSS = """
:root{--bg:#f3ecdc;--ink:#2b2620;--dim:#7d7362;--line:#d6cab2;--brass:#8f6a25;--seal:#a83a2e}
@media(prefers-color-scheme:dark){:root{--bg:#1a1815;--ink:#ece4d2;--dim:#9c9280;--line:#3a352d;--brass:#cda75e;--seal:#d0574a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.85 "Microsoft YaHei UI","PingFang SC",sans-serif}
main{max-width:760px;margin:0 auto;padding:56px 20px 96px}h1,h2,h3{font-family:"华文中宋",STZhongsong,"Songti SC",SimSun,serif;line-height:1.35;text-wrap:balance}
h1{font-size:40px;margin:0}h2{font-size:25px;margin:64px 0 16px;border-top:1px solid var(--line);padding-top:24px}h3{font-size:20px;margin:36px 0 8px}
.dim{color:var(--dim);font-size:14px}.motto{color:var(--brass);font-size:19px}.axis{display:grid;grid-template-columns:5em 1fr 5em;gap:12px;align-items:center;margin:10px 0;font-size:14px}
.axis span:last-child{text-align:right}.bar{position:relative;height:6px;background:var(--line)}.bar i{position:absolute;top:0;bottom:0;background:var(--brass)}
.bar b{position:absolute;left:50%;top:-4px;bottom:-4px;width:1px;background:var(--dim)}.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:28px}
svg{width:100%;height:auto;display:block}.ev{display:grid;grid-template-columns:5.5em 3em 1fr;gap:10px;padding:5px 0;font-size:15px}.ev.big p{color:var(--seal)}.ev p{margin:0;overflow-wrap:anywhere}
.ev:target{outline:2px solid var(--brass);outline-offset:4px}a{color:var(--seal);text-decoration:none;font-size:.8em}.say{margin:18px 0}.say.me{padding-left:28px;color:var(--brass)}
.say p{margin:0 0 .5em}dl{display:grid;grid-template-columns:4em 3em 1fr;gap:4px 12px;margin:16px 0}dd{margin:0}dt{color:var(--brass)}
table{border-collapse:collapse;width:100%;font-size:15px;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line)}th{font-weight:400;color:var(--dim)}
@media(max-width:520px){h1{font-size:30px}.ev{grid-template-columns:4.6em 1fr}.ev .k{display:none}}
"""


def _t(s) -> str:
    s = html.escape(str(s))
    return re.sub(r"\[#(\d+)\]", r'<a href="#e\1">[\1]</a>', s)


def _paras(s) -> str:
    return "".join(f"<p>{_t(x)}</p>" for x in str(s).split("\n") if x.strip())


def _spark(vals, label, value) -> str:
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    pts = " ".join(f"{i / (len(vals) - 1) * 198 + 1:.1f},{58 - (v - lo) / ((hi - lo) or 1) * 54:.1f}" for i, v in enumerate(vals))
    return (f'<div><div>{label}　<strong>{value}</strong></div><svg viewBox="0 0 200 60" role="img" aria-label="{label}走势">'
            f'<polyline points="{pts}" fill="none" stroke="var(--brass)" stroke-width="2" stroke-linejoin="round"/></svg></div>')


def _bars(rows) -> str:
    """rows: [(标签, 增长率)]，零线上下的柱图。"""
    if not rows:
        return ""
    hi, lo = max(0.01, *(v for _, v in rows)), min(0, *(v for _, v in rows))
    w, k = 720 / len(rows), 120 / (hi - lo)
    zero = 10 + hi * k
    o = [f'<line x1="0" x2="720" y1="{zero:.1f}" y2="{zero:.1f}" stroke="var(--dim)"/>']
    for i, (lab, v) in enumerate(rows):
        o.append(f'<rect x="{i * w + w * .12:.1f}" y="{zero - max(0, v) * k:.1f}" width="{w * .76:.1f}" height="{max(1, abs(v) * k):.1f}" '
                 f'fill="var({"--seal" if v < 0 else "--brass"})"><title>{lab} {v:+.1%}</title></rect>')
        if i % max(1, len(rows) // 8) == 0 and i * w < 680:
            o.append(f'<text x="{i * w:.1f}" y="152" font-size="13" fill="var(--dim)">{lab}</text>')
    return f'<svg viewBox="0 0 720 158" role="img" aria-label="GDP 增长率">{"".join(o)}</svg>'


def _nation(g, s, n) -> str:
    if not n:
        return ""
    gr, h = nation_mod.growth(s["history"]), n["hdi"]
    o = [f"<h2>国势</h2><h3>{n['grade']}，{n['total']:.0f} 分</h3>"]
    if h:
        o.append(f"<p>发展指数 {h['value']:.2f}，列 {h['of']} 国中第 {h['rank']}（健康 {h['健康']:.2f}，教育 {h['教育']:.2f}，收入 {h['收入']:.2f}）。</p>")
    o.append("<table><tr><th>项目<th>得分<th>数值<th>名次</tr>" + "".join(
        f"<tr title=\"{_t(i['basis'])}\"><td>{k}<td>{i['score']:.1f} / {i['max']:.0f}<td>{_t(i['value'])}<td>{i['rank']} / {i['of']}</tr>" for k, i in n["items"].items()) + "</table>")
    o.append("<h3>每年 GDP 增长率</h3>" + _bars([(y, r) for y, r in gr["years"]]))
    o.append("<h3>每半年 GDP 增长率</h3>" + _bars([(f"{y}{'下' if i else '上'}", r) for y, i, r in gr["halves"][-40:]]))
    o.append("<p class=dim>半年数字未折算成年率。GDP 为游戏内名义值。</p>")
    return "".join(o)


def render(g: Game, gd: GameData) -> str:
    s, t = g.snapshot(), g.timeline[-1]
    sc, lv, st = t["score"], t["leviathan"], s["stats"]
    o = [f"<h1>{_t(s['player']['name'])}史</h1><p class=dim>开卷 {g.timeline[0]['date']}，止于 {s['date']}</p>"]
    for r in g.chronicle(roles=("定论",))[-1:]:
        head, _, body = r["text"].partition("\n")
        o.append(f"<h2>{_t(head)}</h2>{_paras(body)}")
    o.append(f"<h2>主义</h2><h3>{_t(sc['label'])}</h3><p class=motto>“{_t(sc['motto'])}”</p>")
    for a, (lo, hi) in AXES.items():
        v = sc["axes"][a]
        o.append(f'<div class=axis><span>{lo}</span><div class=bar title="{AXIS_NAME[a]} {v:+d}"><i style="left:{50 + min(0, v) / 2}%;width:{abs(v) / 2}%"></i><b></b></div><span>{hi}</span></div>')
    o.append(f"<p class=dim>言行一致度 {sc['consistency']}" + (f"：{_t(sc['hypocrisy'])}" if sc["hypocrisy"] else "") + "</p>")
    if g.trajectory():
        o.append(f"<p>{_t(g.trajectory())}</p>")
    o.append(f"<h2>利维坦</h2><p>{_t(lv['portrait'])}</p><dl>" + "".join(
        f"<dt>{k}</dt><dd>{v}</dd><dd class=dim>{_t(lv['basis'][k])}</dd>" for k, v in lv["parts"].items()) + "</dl>")
    ser = s["series"]
    o.append("<div class=charts>" + _spark(ser["gdp"], "国内生产总值", f"{(st['gdp'] or 0) / 1e6:,.0f} 百万镑")
             + _spark(ser["literacy"], "识字率", f"{st['literacy'] or 0:.0%}") + _spark(ser["sol"], "民生水准", f"{st['sol'] or 0:.1f}")
             + f"</div><p class=dim>三图均自开局至 {s['date']}。</p>")
    o.append(_nation(g, s, t.get("nation")))
    if g.oath:
        v = oath_mod.verdict(g.oath)
        o.append(f"<h2>誓言</h2><h3>{_t(g.oath['name'])}</h3><p>{_t(g.oath['text'])}</p><p>信誉 {v['credit']:.0f}，守誓 {v['rate']:.0%}，触红线 {v['breaches']} 次，评为“{v['title']}”。</p>")
        o += [f"<p class=dim>{b['date']}　{_t(b['text'])}：{_t(b['fact'])}</p>" for b in g.oath["breaches"]]
    ch = g.chronicle(roles=("编年史",))
    if ch:
        o.append("<h2>编年史</h2>")
        for r in ch:
            head, _, body = r["text"].partition("\n")
            o.append(f"<h3>{_t(head)}</h3><p class=dim>修于 {r['date']}</p>{_paras(body)}")
    talk = g.chronicle(roles=("史官", "君上"))
    if talk:
        o.append("<h2>起居注</h2>")
        o += [f'<div class="say{" me" if r["role"] == "君上" else ""}"><div class=dim>{r["role"]}　{r["date"]}</div>{_paras(r["text"])}</div>' for r in talk]
    o.append("<h2>纪事本末</h2>")
    year = None
    for e in sorted(g.live_events(), key=lambda e: (date_key(e["date"]), e["id"])):
        y, _, md = e["date"].partition(".")
        if y != year:
            o.append(f"<h3>{y} 年</h3>")
            year = y
        o.append(f'<div class="ev{" big" if e["level"] == 3 else ""}" id="e{e["id"]}"><span class=dim>{md}</span><span class="dim k">{e["kind"]}</span><p>{_t(e["text"])}</p></div>')
    return (f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{_t(s['player']['name'])}史</title><style>{CSS}</style></head><body><main>{''.join(o)}</main></body></html>")


def write(g: Game, gd: GameData) -> str:
    p = g.dir / f"{re.sub(r'[^0-9A-Za-z一-鿿]', '', g.snapshot()['player']['name'])}史.html"
    p.write_text(render(g, gd), encoding="utf-8")
    return str(p)
