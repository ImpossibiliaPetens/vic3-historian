"""由旧稿取贴图，拼成 design/建造面板样稿.html"""
import re
from pathlib import Path
D = Path(__file__).resolve().parent.parent
old = (D / "建造样稿.html").read_text(encoding="utf-8")
IC = re.search(r"const IC=(\{.*?\});", old, re.S)[1]
UI = re.search(r"const UI=(\{.*?\})", old, re.S)[1]
import json
ui = json.loads(UI)
bg = re.findall(r"url\((data:[^)]+)\)", old)
body, ti = bg[0], next((b for b in bg if b != bg[0]), bg[0])
g = lambda k: f'<img alt="" src="{ui[k]}">'
CSS = """
:root{color-scheme:dark;--ink:#ece4d4;--dim:#b3aa99;--gold:#d9b06a;--bz:#8a6c3c;--g:#2f58a8;--l:#a8782c;--p:#3d8f83}
*{box-sizing:border-box;min-width:0}body{margin:0;background:#12100f url(BODY);background-blend-mode:multiply;color:var(--ink);font:15px/1.45 "Noto Serif SC","Source Han Serif SC",SimSun,serif;font-variant-numeric:tabular-nums}
main{max-width:1120px;margin:0 auto;padding:18px;display:grid;grid-template-columns:minmax(0,660px) minmax(0,1fr);gap:18px;align-items:start}@media(max-width:900px){main{grid-template-columns:minmax(0,1fr)}}
.vp{background:#262d2e;border:2px solid var(--bz);box-shadow:0 0 0 1px #0a0a0a,inset 0 0 0 1px #0a0a0a,0 16px 44px #000a}
.ti{height:70px;display:flex;align-items:center;justify-content:center;gap:16px;font-size:27px;font-weight:700;background:linear-gradient(#34333fcc,#1f1f28cc),url(TI);border-bottom:2px solid var(--bz)}#side .ti{height:58px;font-size:22px}.ti span{font-size:15px;font-weight:400;color:var(--dim)}
button{font:inherit;color:var(--ink);background:#2b2f3f;border:1px solid #6d5a37;border-radius:3px;cursor:pointer}button:hover:not(:disabled){filter:brightness(1.25)}button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--gold);outline-offset:1px}button:disabled{opacity:.4;cursor:default}
.tabs{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;padding:8px 10px 0;border-bottom:1px solid #6d5a37}.tabs span{border:1px solid #6d5a37;border-bottom:0;border-radius:7px 7px 0 0;text-align:center;padding:5px;color:#a39c8e}.tabs span:first-child{color:var(--ink);background:#30383a}
.sec{display:flex;gap:12px;align-items:center;padding:12px}.sec>img{width:72px;height:72px}.sec b{font-size:26px;line-height:1}.sec .nm{color:var(--dim)}.bad{color:#e8705c}
#split{display:grid;grid-template-columns:230px 1fr;gap:22px;align-items:center;margin:0 20px 16px}#split svg{width:230px;filter:drop-shadow(0 5px 9px #0009)}.pie{cursor:pointer}.pie:hover{filter:brightness(1.15)}.pie text{fill:#fff;font-size:19px;font-weight:700;text-anchor:middle;paint-order:stroke;stroke:#0008;stroke-width:3px;pointer-events:none}
.lg{display:grid;gap:8px}.sr{display:grid;grid-template-columns:1fr 38px 62px 38px 70px;gap:7px;align-items:center;padding:7px 10px;border:1px solid #454b4b;background:#1f2526}.sr[data-on=true]{border-color:var(--gold);background:#30363a}.sr button{height:36px;font-size:19px;padding:0}.sr .nm2{display:flex;align-items:center;gap:11px;background:none;border:0;font-size:17px;text-align:left}.nm2 i{width:18px;height:18px;border:1px solid #0b0d0e}.sr b{font-size:21px;text-align:center}.sr em{font-style:normal;text-align:right;color:var(--gold)}
#fx{margin:0 20px 14px;display:grid;gap:3px}#fx div{display:flex;justify-content:space-between;color:var(--dim)}#fx b{color:var(--ink);font-weight:600}
button.g{background:var(--g)}button.l,.two .l{background:var(--l)}button.p{background:var(--p)}
.hh{padding:7px 14px;background:linear-gradient(#34333fcc,#23232ccc),url(TI);border-block:1px solid var(--bz);font-size:17px}
.fl{display:grid;grid-template-columns:86px minmax(0,1fr);gap:8px;align-items:center;padding:4px 12px}.fl>div{display:flex;gap:5px}.fl .ic{flex:1;height:34px;display:grid;place-items:center;background:#2b2f3f;border:1px solid #6d5a37;border-radius:3px}.fl .ic:first-child{background:#3c4a4a;border-color:var(--gold)}.ic img{width:24px;height:24px}#src button{flex:1;min-height:36px}#src [aria-pressed=true]{background:#1f4a42;border-color:var(--gold);box-shadow:inset 0 0 0 1px var(--gold)}
#keep{background:#a8782c2e;border-block:1px solid #a8782c88;margin:5px 0 0;padding-block:7px}#keep[hidden]{display:none}#keep button{width:40px;height:36px;font-size:18px}#keep b{font-size:20px;min-width:58px;text-align:center;align-self:center}
#list{padding:10px 0 14px;min-height:392px}.row{height:42px;display:flex;align-items:center;gap:6px;margin:0 8px;padding-right:5px;background:linear-gradient(90deg,transparent 35%,var(--c));cursor:default}.g .row{--c:#2f58a8b0}.l .row{--c:#a8782cb0;cursor:pointer}.p .row{--c:#3d8f83b0}.row.sel{box-shadow:inset 0 0 0 2px var(--gold)}.row>small{width:30px;text-align:right}.row>img{width:35px;height:35px}.row u{text-decoration:none;width:84px;text-align:center;font-size:14px}
.bar{flex:1;height:27px;position:relative;background:#14181a;border:1px solid #6d5a37;overflow:hidden;display:flex;align-items:center;justify-content:space-between;padding:0 9px;font-size:14px;white-space:nowrap}.bar s{position:absolute;inset:0 auto 0 0;background:linear-gradient(#3d7378,#2a5358)}.bar span,.bar em{position:relative;font-style:normal}.bar i{font-style:normal;color:var(--gold);margin-right:10px}.dead .bar s{background:#4d4540}.dead em{color:#e8705c}
.rb{width:31px;height:31px;border-radius:50%;padding:0;flex:none;background:#33402a;border:2px solid #a98548;font-size:14px;font-weight:700;line-height:1}
#side section{padding:11px 16px;border-bottom:1px solid #454b4b}#side h3{margin:0 0 7px;font-size:16px;font-weight:600;display:flex;justify-content:space-between}#side h3 b{color:var(--gold)}#side p{margin:0;color:var(--dim)}
.pips{display:grid;grid-template-columns:repeat(30,1fr);gap:2px}.pips i{height:15px;background:#1a1f20;border:1px solid #33393a}.pips .can{background:#4a4030;border-color:#7a6236}.pips .on{background:linear-gradient(#e0b35c,#a8782c);border-color:#f0cf8a}.ax{display:none}
.two{display:flex;gap:3px;height:46px}.two div{display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.15;font-size:13px;min-width:62px;border:1px solid #0b0d0e}.two b{font-size:17px}.two .n{background:#3b4250}
dl{display:grid;grid-template-columns:1fr auto;gap:3px 12px;margin:0}dt{color:var(--dim)}dd{margin:0;text-align:right}.sum{border-top:1px solid #6d5a37;padding-top:3px;color:var(--ink);font-weight:600}
.acts{display:grid;grid-template-columns:1fr 1fr;gap:7px;padding:12px 14px}.acts button{display:grid;grid-template-columns:34px 1fr;text-align:left;padding:6px 8px;align-items:center;column-gap:8px;font-size:15px}.acts b{grid-row:1/3;width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:#33402a;border:2px solid #a98548}.acts small{font-size:13px;color:var(--dim);line-height:1.25}
#say{min-height:26px;padding:0 14px 8px;color:var(--gold)}
"""
html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>建造面板样稿</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS.replace('BODY', body).replace('TI)', ti + ')')}</style></head><body><main>
<div class="vp"><div class="ti">建造</div><div class="tabs"><span>本国队列</span><span>外国队列（0）</span><span>船舰</span></div>
<div class="sec">{g('camp')}<div><div class="nm">建造部门，每周</div><b id="tot"></b>　<span class="bad" id="cost"></span></div></div><div id="split"></div><div id="fx"></div>
<div class="hh">建造队列</div><div class="fl" style="margin-top:6px"><span>位置</span><div>{''.join(f'<span class="ic">{g(k)}</span>' for k in ('all', 'domestic', 'foreign'))}</div></div><div class="fl"><span>群组</span><div>{''.join(f'<span class="ic">{g(k)}</span>' for k in ('all', 'development', 'rural', 'urban'))}</div></div>
<div class="fl"><span>资金来源</span><div id="src"></div></div>
<div id="list"></div></div><div class="vp" id="side"></div></main><script>const IC={IC};
{(Path(__file__).with_suffix('.js')).read_text(encoding='utf-8')}</script></body></html>"""
(D / "建造面板样稿.html").write_text(html, encoding="utf-8", newline="\n")
print(len(html))
