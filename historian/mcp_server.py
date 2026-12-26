"""MCP 服务（标准输入输出）。任何支持 MCP 的 Claude 界面都能接入史册。"""
from __future__ import annotations

import json
import sys

from . import digest, store
from .gamedata import GameData

S = {"type": "string"}
TOOLS = {
    "current_state": ("查当前局势：国体、法律、经济、外交、意识形态概要", {}),
    "search_events": ("按关键词、类别（法律/政体/营造/财政/内政/经济/科技/外交/战争/疆域/内乱/民情/国势/财富/誓言）、起止日期（如 1870 或 1870.5.1）查往事",
                      {"keyword": S, "kind": S, "since": S, "until": S, "limit": {"type": "integer"}}),
    "buildings": ("查各州产业。region 为州名（如 山东），building 为建筑名（如 炼钢厂），均可留空", {"region": S, "building": S}),
    "read_chronicle": ("读史册：起居问答、太史公曰、编年史", {"limit": {"type": "integer"}}),
    "national_report": ("国势评分、十项发展指标与名次、发展指数、历年与半年 GDP 增长率、与列强对照", {}),
    "wealth_report": ("财富分配：最富 1% 所得、三阶层人口与收入、投资池与国库国债、公司与庄园的产业增减、金融刻度", {}),
    "economy_change": ("查 GDP 为何涨跌：两个日期之间各行业、各州、物价的变化。since、until 如 1892 或 1892.7.1，留空则比较最近一年", {"since": S, "until": S}),
    "ideology_report": ("意识形态五轴得分及逐条依据", {}),
    "leviathan_report": ("利维坦画像及依据", {}),
    "oath_status": ("誓言与信誉", {}),
    "append_chronicle": ("在史册末尾添一段文字", {"text": S}),
}
REQUIRED = {"append_chronicle": ["text"]}


def call(name: str, a: dict, gd: GameData) -> str:
    g = store.current()
    if not g:
        return "史册尚空：还没有读到任何存档。"
    if name == "current_state":
        return digest.state(g, gd)
    if name == "search_events":
        lim = max(1, min(80, int(a.get("limit") or 30)))
        return digest.events(g.search(a.get("keyword") or "", a.get("kind") or "", a.get("since") or "", a.get("until") or "", lim))
    if name == "buildings":
        return digest.buildings(g, gd, a.get("region") or "", a.get("building") or "")
    if name == "read_chronicle":
        return digest.chronicle(g.chronicle(max(1, min(60, int(a.get("limit") or 20)))))
    if name == "national_report":
        return digest.nation(g)
    if name == "wealth_report":
        return digest.wealth(g, gd)
    if name == "economy_change":
        return digest.economy(g, gd, a.get("since") or "", a.get("until") or "")
    if name == "ideology_report":
        return digest.ideology(g)
    if name == "leviathan_report":
        return digest.leviathan(g)
    if name == "oath_status":
        return digest.oath(g)
    if name == "append_chronicle":
        g.note("史官", str(a["text"])[:4000])
        return "已入史册。"
    raise KeyError(name)


def serve() -> None:
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    gd = None
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if "id" not in m:
            continue
        r: dict = {"jsonrpc": "2.0", "id": m["id"]}
        method, p = m.get("method"), m.get("params") or {}
        if method == "initialize":
            r["result"] = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                           "serverInfo": {"name": "vic3-historian", "version": "1.0"}}
        elif method == "tools/list":
            r["result"] = {"tools": [{"name": n, "description": d, "inputSchema": {
                "type": "object", "properties": props, "required": REQUIRED.get(n, [])}} for n, (d, props) in TOOLS.items()]}
        elif method == "tools/call":
            try:
                gd = gd or GameData.load()
                text, err = call(p.get("name"), p.get("arguments") or {}, gd), False
            except Exception as e:  # 工具出错要告诉对方，而不是让服务退出
                text, err = f"查阅失败：{type(e).__name__}: {e}", True
            r["result"] = {"content": [{"type": "text", "text": text}], "isError": err}
        elif method == "ping":
            r["result"] = {}
        else:
            r["error"] = {"code": -32601, "message": "method not found"}
        print(json.dumps(r, ensure_ascii=False), flush=True)
