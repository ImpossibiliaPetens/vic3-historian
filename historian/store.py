"""史册的存储。每局游戏（playthrough）一个目录，全部是本地文本文件。"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import events as ev_mod
from . import aftermath, economy, ideology, leviathan, nation, oath, paths, strife, wealth
from .gamedata import GameData
from .snapshot import date_key


class Game:
    def __init__(self, pid: str):
        self.id = re.sub(r"[^\w\-]", "_", pid or "unknown")
        self.dir = paths.DATA_DIR / "games" / self.id
        self.timeline: list[dict] = self._load("timeline.json", [])
        self.events: list[dict] = self._load("events.json", [])
        self.oath: dict | None = self._load("oath.json", None)

    def _load(self, name, default):
        p = self.dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def save(self):
        paths.write_json(self.dir / "timeline.json", self.timeline, compact=True)
        paths.write_json(self.dir / "events.json", self.events, compact=True)
        paths.write_json(self.dir / "oath.json", self.oath)

    # 快照
    def snapshot(self, date: str | None = None) -> dict | None:
        if date is None:
            if not self.timeline:
                return None
            date = self.timeline[-1]["date"]
        return self._load(f"snapshots/{date}.json", None)

    @property
    def date(self) -> str | None:
        return self.timeline[-1]["date"] if self.timeline else None

    def near(self, date: str | None = None, years=1.0) -> dict | None:
        """最接近某日的一次记录；不给日期则取约一年前的。不含最新一次。"""
        old = self.timeline[:-1]
        if not old:
            return None
        if date:
            return min(old, key=lambda t: abs(ideology.years_between(t["date"], date)))
        return min(old, key=lambda t: abs(ideology.years_between(t["date"], self.date) - years))

    def rich_past(self, years=1.0) -> dict | None:
        """约一年前、且录有财富的那次记录（装此页之前的旧档没有）。"""
        old = [t for t in self.timeline[:-1] if t.get("wealth")]
        return min(old, key=lambda t: abs(ideology.years_between(t["date"], self.date) - years)) if old else None

    def live_events(self) -> list[dict]:
        return [e for e in self.events if not e.get("void")]

    # 史册：逐行追加，悬浮窗和 MCP 服务可以同时写
    def note(self, role: str, text: str, date: str | None = None, **extra) -> dict:
        self.dir.mkdir(parents=True, exist_ok=True)
        rec = {"date": date or self.date, "real": time.strftime("%Y-%m-%d %H:%M"), "role": role, "text": text, **extra}
        with open(self.dir / "chronicle.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def chronicle(self, limit: int | None = None, roles=None) -> list[dict]:
        p = self.dir / "chronicle.jsonl"
        if not p.exists():
            return []
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if roles is None or r["role"] in roles:
                out.append(r)
        return out[-limit:] if limit else out

    # 吸收一份新快照
    def ingest(self, s: dict, gd: GameData) -> dict:
        """返回 {"status": first|new|same|rewind, "events": [...]}。"""
        date, status = s["date"], "new"
        if self.timeline and date_key(date) == date_key(self.date):
            return {"status": "same", "events": self._fill(s, gd)}
        if self.timeline and date_key(date) < date_key(self.date):
            status = "rewind"
            self._rewind(date)
        prev = self.timeline[-1] if self.timeline else {}
        marks = json.loads(json.dumps(prev.get("marks") or {}))
        if not self.timeline:
            # 回到了第一份记录之前：旧的追记也不再可靠，全部重写
            for e in self.events:
                e["void"] = True
            fresh = ev_mod.founding(s, gd)
            status = "first" if status == "new" else status
        elif date_key(self.date) == date_key(date):
            self.save()
            self._fill_wealth(self.snapshot(), s)
            return {"status": status, "events": []}
        else:
            old = self.snapshot()
            fresh = ev_mod.diff(old, s, gd, marks, self._told())
            more = aftermath.later(self, old, s, fresh, gd)
            ended = {e["data"].get("war") for e in fresh if "civil_war_end" in e["tags"]}
            for w in old.get("strife") or []:
                if w["key"] in ended and w["rebel"]:
                    more += aftermath.settle(self, w, s, gd)
            fresh += more
        self._add(fresh)
        sc = ideology.score(s, self.events, gd)
        broken = oath.check(self.oath, s, sc, fresh)
        self._add(broken)
        nat = nation.assess(s)
        told = nation.news(prev.get("nation"), nat, s, prev.get("date"), marks)
        told += self._gdp_drop(s, gd, marks)
        told += wealth.news(prev.get("wealth"), s.get("wealth"), date, marks, ev_mod._ev)
        self._add(told)
        self.timeline.append({"date": date, "score": sc, "leviathan": leviathan.measure(s, self.events, gd), "nation": nat, "marks": marks,
                              "wealth": wealth.brief(s.get("wealth")),
                              "oath": json.loads(json.dumps(self.oath)), "stats": s["stats"]})
        slim = {k: v for k, v in s.items() if k != "world"}  # 各国数据算完即弃，免得每月存档撑大磁盘
        paths.write_json(self.dir / "snapshots" / f"{date}.json", slim, compact=True)
        self.save()
        paths.write_json(paths.DATA_DIR / "current.json", {"game": self.id})
        return {"status": status, "events": fresh + broken + told}

    def _told(self) -> set:
        return {e["data"].get("war") for e in self.live_events() if "civil_war_sides" in e["tags"]}

    def _fill_wealth(self, old: dict | None, s: dict):
        if not old or not s.get("wealth") or old.get("wealth"):
            return
        old["wealth"], last = s["wealth"], self.timeline[-1]
        last["wealth"] = wealth.brief(s["wealth"])
        wealth.news(None, {**s["wealth"], "hb": {}}, self.date, last.setdefault("marks", {}), ev_mod._ev)  # 只立基准，不记事
        paths.write_json(self.dir / "snapshots" / f"{self.date}.json", old, compact=True)
        self.save()

    def _fill(self, s: dict, gd: GameData) -> list[dict]:
        """重读同一存档时，补上旧版漏记的内战与财富。"""
        old = self.snapshot()
        self._fill_wealth(old, s)
        fresh = strife.news(old, s, gd, ev_mod._ev, self._told()) if old else []
        if not old or "strife" in old and not fresh:
            return []
        self._add(fresh)
        paths.write_json(self.dir / "snapshots" / f"{self.date}.json", {**old, "strife": s.get("strife") or []}, compact=True)
        self.save()
        return fresh

    def _gdp_drop(self, s: dict, gd: GameData, marks: dict) -> list[dict]:
        """GDP 自高点跌去百分之三，便记一笔，并写明拖累者。"""
        now, peak = s["stats"]["gdp"], marks.get("peak")
        if not now:
            return []
        if not peak or now >= peak[1]:
            marks["peak"] = [s["date"], now]
            return []
        if now > peak[1] * .97:
            return []
        marks["peak"] = [s["date"], now]
        old = self.snapshot(peak[0])
        c = economy.compare(old, s) if old else None
        down = economy.summary(c, gd, economy.goods_names(s, gd))[1] if c else []
        return [ev_mod._ev(s["date"], 2, "国势", f"GDP 自 {peak[0]} 以来跌去 {1 - now / peak[1]:.1%}"
                           + (f"，拖累最重者：{'；'.join(down)}" if down else "") + "。", ["gdp_drop"])]

    def _add(self, evs):
        n = max((e["id"] for e in self.events), default=0)
        for i, e in enumerate(evs, 1):
            e["id"] = n + i
        self.events += evs

    def _rewind(self, date: str):
        """玩家读了旧档：该日期之后的记载作废（保留原文但不再计入）。"""
        k = date_key(date)
        self.timeline = [t for t in self.timeline if date_key(t["date"]) <= k]
        for e in self.events:
            if date_key(e["date"]) > k:
                e["void"] = True
        self.oath = self.timeline[-1]["oath"] if self.timeline else None
        self.note("史馆", f"君上回溯至 {date}，此后旧事作废，另起一卷。", date)

    def swear(self, o: dict):
        self.oath = oath.swear(o, self.date)
        self.oath["drift"] = oath.drifting(self.oath, self.snapshot(), self.timeline[-1]["score"])
        self._mark(ev_mod._ev(self.date, 3, "誓言", f"君上立誓“{o['name']}”：{o['text']}", ["oath_sworn"]))

    def renounce(self):
        if self.oath and self.oath["status"] == "active":
            self._mark(oath.renounce(self.oath, self.date))

    def _mark(self, e):
        self._add([e])
        if self.timeline:
            self.timeline[-1]["oath"] = json.loads(json.dumps(self.oath))
        self.save()

    # 查询
    def search(self, keyword="", kind="", since="", until="", limit=30, min_level=1) -> list[dict]:
        out = []
        for e in self.live_events():
            if keyword and keyword not in e["text"] or kind and kind != e["kind"] or e["level"] < min_level:
                continue
            if since and date_key(e["date"]) < date_key(since) or until and date_key(e["date"])[:len(date_key(until))] > date_key(until):
                continue
            out.append(e)
        out.sort(key=lambda e: date_key(e["date"]))
        return out[-limit:]

    def trajectory(self) -> str | None:
        return ideology.trajectory([t["score"] for t in self.timeline])


def current() -> Game | None:
    p = paths.DATA_DIR / "current.json"
    if not p.exists():
        return None
    g = Game(json.loads(p.read_text(encoding="utf-8"))["game"])
    return g if g.timeline else None


def list_games() -> list[Path]:
    d = paths.DATA_DIR / "games"
    return sorted(d.iterdir()) if d.exists() else []
