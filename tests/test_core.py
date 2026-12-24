import copy
import io
import json
import os
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from historian import aftermath, autostart, digest, economy, events, melt, ideology, leviathan, mcp_server, nation, oath, paths, report, store, strife, worldstats  # noqa: E402
from historian.brain import Brain, _json, clean_env, period  # noqa: E402
from historian.gamedata import GameData  # noqa: E402
from historian.savefile import BinarySaveError, SaveFile  # noqa: E402
from historian.watcher import Watcher, parse_in_child  # noqa: E402
from historian.winapi import png  # noqa: E402

GD = GameData({"law_autocracy": "专制", "law_universal_suffrage": "普选", "building_steel_mill": "炼钢厂", "STATE_A": "甲州",
               "ig_landowners": "地主", "ig_trade_unions": "工会"},
              {"law_autocracy": "lawgroup_distribution_of_power", "law_universal_suffrage": "lawgroup_distribution_of_power"})


def snap(date="1850.1.1", **kw):
    s = {"schema": 1, "playthrough": "p1", "date": date, "version": "1.15", "player": {"id": 1, "tag": "AAA", "name": "测试国", "user": ""},
         "government": "gov_x", "ruler": {"id": 5, "name": "某君", "ideology": None}, "capital": "STATE_A",
         "laws": {"lawgroup_distribution_of_power": {"law": "law_autocracy", "since": "1836.1.1"}}, "enacting": None,
         "igs": {"ig_landowners": {"clout": .5, "gov": True, "approval": 0}, "ig_trade_unions": {"clout": .1, "gov": False, "approval": 0}},
         "stats": {"gdp": 5e7, "literacy": .3, "sol": 10, "prestige": 10, "pop": 10_000_000, "pop_lower": 9e6, "pop_middle": 9e5, "pop_upper": 1e5,
                   "radicals": 100_000, "loyalists": 0, "voters": 0, "unemployed": 0, "workforce": 1, "soldiers": 20000, "primary_pop": 9e6},
         "series": {"gdp": [1, 2, 3], "literacy": [.1, .2], "sol": [9, 10]},
         "budget": {"income": 10, "expense": 9, "money": 5, "tax": "medium", "gov_wages": "medium", "mil_wages": "medium"}, "subsidized": [],
         "states": {"1": {"region": "STATE_A", "inc": 1, "pop": 10_000_000}}, "buildings": {"1": {"building_steel_mill": [10, 0, 0]}}, "queue": [],
         "institutions": {}, "decrees": [], "movements": {}, "companies": [], "techs": [], "treaties": {}, "subjects": {}, "overlord": None,
         "pacts": [], "plays": {}, "civil_wars": [], "suppressing": 0, "bloc": None, "last_civil_war": None, "movement_defeats": []}
    s.update(copy.deepcopy(kw))
    return s


class Events(unittest.TestCase):
    def tags(self, a, b):
        return {t for e in events.diff(a, b, GD) for t in e["tags"]}

    def test_nothing_changed(self):
        self.assertEqual(events.diff(snap(), snap("1850.7.1"), GD), [])

    def test_law_change_uses_its_own_date(self):
        b = snap("1851.1.1", laws={"lawgroup_distribution_of_power": {"law": "law_universal_suffrage", "since": "1850.6.3"}})
        e = events.diff(snap(), b, GD)[0]
        self.assertEqual((e["date"], e["level"]), ("1850.6.3", 3))
        self.assertIn("废《专制》，行《普选》", e["text"])

    def test_state_and_private_construction_are_told_apart(self):
        b = snap("1851.1.1", buildings={"1": {"building_steel_mill": [18, 5, 0]}})
        ev = {t: e for e in events.diff(snap(), b, GD) for t in e["tags"]}
        self.assertEqual(ev["state_build"]["data"]["levels"], 5)
        self.assertIn("甲州增 5 级", ev["state_build"]["text"])
        self.assertEqual(ev["private_build"]["data"]["levels"], 3)
        self.assertNotIn("nationalize", ev)

    def test_nationalize_and_privatize(self):
        gov = snap(buildings={"1": {"building_steel_mill": [10, 8, 0]}})
        self.assertIn("nationalize", self.tags(snap(), {**gov, "date": "1851.1.1"}))
        self.assertIn("privatize", self.tags(gov, snap("1851.1.1")))

    def test_aggression_only_when_we_start_it(self):
        p = {"type": "dp_conquer_state", "initiator": "测试国", "target": "乙国", "since": "1850.3.1", "war": False}
        self.assertIn("aggression", self.tags(snap(), snap("1851.1.1", plays={"9": {**p, "role": "发起方"}})))
        self.assertNotIn("aggression", self.tags(snap(), snap("1851.1.1", plays={"9": {**p, "role": "目标"}})))

    def test_war_starts_and_ends(self):
        p = {"type": "dp_conquer_state", "role": "目标", "initiator": "乙国", "target": "测试国", "since": "1850.3.1", "war": True}
        a = snap("1851.1.1", plays={"9": p})
        self.assertIn("war", self.tags(snap(), a))
        self.assertIn("peace", self.tags(a, snap("1852.1.1")))

    def test_land(self):
        two = {"1": {"region": "STATE_A", "inc": 1, "pop": 1}, "2": {"region": "STATE_B", "inc": 1, "pop": 1}}
        self.assertIn("land_gained", self.tags(snap(), snap("1851.1.1", states=two)))
        self.assertIn("land_lost", self.tags(snap(states=two), snap("1851.1.1")))


def war(risen=True, **kw):
    side = {"government": "gov_x", "ruler": {"name": "某君", "ideology": None}, "pop": 1e6, "soldiers": 1e4, "gdp": 1, "states": 1}
    law = lambda l, d="1836.1.1": {"lawgroup_distribution_of_power": {"law": l, "since": d}}  # noqa: E731
    ig = {"ig": "ig_landowners", "clout": .3, "gov": True, "approval": -20, "leader": None}
    w = {"key": "c1", "type": "revolution", "me": "court", "progress": 1, "movement": "movement_x", "ideology": "ideology_x", "capital": "STATE_A",
         "igs": [ig], "regions": ["STATE_A", "STATE_B"], "places": 2, "since": "1850.2.1" if risen else None, "war": False,
         "court": {**side, "name": "测试国", "laws": law("law_universal_suffrage", "1849.6.1"), "gov": [], "allies": [], "dead": 0, "support": None},
         "rebel": {**side, "name": "叛军", "laws": law("law_autocracy"), "gov": [ig], "allies": ["甲国"], "dead": 20000, "support": None} if risen else None}
    return copy.deepcopy({**w, **kw})


class Strife(unittest.TestCase):
    gd = GameData(GD.names, GD.law_groups, progress={"law_autocracy": -100, "law_universal_suffrage": 100},
                  stances={"ideology_x": {"law_autocracy": 2, "law_universal_suffrage": -2}})

    def texts(self, a, b):
        return [e["text"] for e in events.diff(a, b, self.gd) if e["kind"] == "内乱"]

    def test_rising_tells_who_why_and_what_differs(self):
        t = "".join(self.texts(snap(strife=[]), snap("1850.3.1", strife=[war()])))
        for want in ("地主", "1849.6.1 所行《普选》，正犯其忌", "朝廷行《普选》，叛党行《专制》", "朝廷为进步一方，叛党为守旧一方", "助叛党者甲国"):
            self.assertIn(want, t)

    def test_plot_names_the_demand_before_any_rebel_state_exists(self):
        t = self.texts(snap(strife=[]), snap("1850.3.1", strife=[war(False)]))
        self.assertEqual(len(t), 1)
        self.assertIn("废《普选》、行《专制》", t[0])
        self.assertIn("对朝廷好感 -20", t[0])

    def test_progressive_rebels(self):
        w = war()
        w["court"]["laws"], w["rebel"]["laws"] = w["rebel"]["laws"], w["court"]["laws"]
        self.assertEqual(strife.leaning(w, self.gd)[0], "rebel")
        w["rebel"]["laws"] = w["court"]["laws"]
        self.assertIsNone(strife.leaning(w, self.gd)[0])
        self.assertIn("所争不在新旧", strife.verdict(w, self.gd))

    def test_told_once_then_only_changes(self):
        a, w = snap("1850.3.1", strife=[war()]), war()
        self.assertEqual(self.texts(a, snap("1850.4.1", strife=[war()])), [])
        w["rebel"]["allies"] = []
        self.assertEqual(self.texts(a, snap("1850.4.1", strife=[w])), ["甲国不再助叛党。"])
        self.assertIn("从乱 2 州今有 1 州在我版图", self.texts(a, snap("1850.5.1", strife=[]))[0])
        self.assertIn("天下易主", self.texts(a, snap("1850.5.1", strife=[], player={"id": 2}))[0])

    def test_old_record_is_filled_in_once(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, "DATA_DIR", Path(d)):
            g = store.Game("p1")
            g.ingest(snap(), self.gd)
            s = snap(strife=[war()])
            self.assertEqual(len(g.ingest(s, self.gd)["events"]), 2)
            self.assertEqual(store.Game("p1").ingest(s, self.gd)["events"], [])

    def test_untold_war_is_filled_in_even_if_snapshot_has_it(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, "DATA_DIR", Path(d)):
            g = store.Game("p1")
            g.ingest(snap(strife=[war()]), self.gd)
            g.events.clear()  # 旧版程序存下了快照，却不会写内战
            ev = g.ingest(snap("1850.3.1", strife=[war()]), self.gd)["events"]
            self.assertEqual(sum("civil_war_sides" in e["tags"] for e in ev), 1)
            ev = g.ingest(snap("1850.4.1", strife=[war()]), self.gd)["events"]
            self.assertEqual([e for e in ev if e["kind"] == "内乱"], [])


class Aftermath(unittest.TestCase):
    """从战前、开战、僵持到了结、周年、废法，走完一整场。"""
    law = staticmethod(lambda l: {"lawgroup_distribution_of_power": {"law": l, "since": "1849.6.1"}})

    def play(self, d, **end):
        g = store.Game("p1")
        ours = {"laws": self.law("law_universal_suffrage"), "states": {"1": {"region": "STATE_A", "inc": 1, "pop": 1}}}
        g.ingest(snap("1850.1.1", strife=[], **ours), Strife.gd)
        for i, m in enumerate((3, 4, 5, 6)):
            w = war(war=True)
            for k, sup in (("court", 80 - 20 * i), ("rebel", 90)):
                w[k].update(support=sup, dead=10000 * (i + 1))
            g.ingest(snap(f"1850.{m}.1", strife=[w], **ours), Strife.gd)
        self.ours = ours
        return g

    def run(self, result=None):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, "DATA_DIR", Path(d)):
            return super().run(result)

    def test_progress(self):
        rows = aftermath.log(self.play(0), "c1")
        self.assertEqual([r["court"]["support"] for r in rows], [80, 60, 40, 20])
        self.assertIn("战意月减 20.", aftermath.trend_text(rows))
        self.assertIn("约 1 个月后归零", aftermath.trend_text(rows))
        self.assertEqual(aftermath.trend_text(rows[:1]), "")

    def test_account_year_later_and_reversal(self):
        g = self.play(0)
        igs = {"ig_landowners": {"clout": .1, "gov": False, "approval": 0}}
        text = lambda r: "".join(e["text"] for e in r["events"] if e["kind"] == "内乱")  # noqa: E731
        t = text(g.ingest(snap("1850.7.1", strife=[], **{**self.ours, "igs": igs}), Strife.gd))
        for want in ("历时 5 个月", "朝廷 4.0 万、叛党 4.0 万", "比之战前（1850.1.1）", "地主 50% → 10%，在野", "朝廷《普选》仍行"):
            self.assertIn(want, t)
        self.assertEqual(text(g.ingest(snap("1851.1.1", strife=[], **{**self.ours, "igs": igs}), Strife.gd)), "")
        self.assertIn("已满一年", text(g.ingest(snap("1851.7.1", strife=[], **{**self.ours, "igs": igs}), Strife.gd)))
        t = text(g.ingest(snap("1851.8.1", strife=[], **{**self.ours, "igs": igs, "laws": self.law("law_autocracy")}), Strife.gd))
        self.assertIn("今此法竟废，改行《专制》，正是对方所求", t)
        self.assertNotIn("已满一年", t)

    def test_rewind_forgets_what_came_after(self):
        g = self.play(0)
        g.ingest(snap("1850.7.1", strife=[], **self.ours), Strife.gd)
        g.ingest(snap("1850.4.15", strife=[war(war=True)], **self.ours), Strife.gd)
        self.assertEqual([r["date"] for r in aftermath.log(g, "c1")], ["1850.3.1", "1850.4.1", "1850.4.15"][:len(g.timeline) - 1])
        self.assertFalse(any("civil_war_account" in e["tags"] for e in g.live_events()))


class Ideology(unittest.TestCase):
    def test_direction_of_laws(self):
        free = snap(laws={"lawgroup_distribution_of_power": {"law": "law_universal_suffrage", "since": "1836.1.1"}},
                    igs={"ig_trade_unions": {"clout": .5, "gov": True, "approval": 0}}, stats={**snap()["stats"], "voters": 3_000_000})
        self.assertGreater(ideology.score(free, [], GD)["axes"]["politics"], 30)
        self.assertLess(ideology.score(snap(), [], GD)["axes"]["politics"], -30)

    def test_ownership_moves_economy(self):
        gov = snap(buildings={"1": {"building_steel_mill": [10, 10, 0]}})
        self.assertLess(ideology.score(gov, [], GD)["axes"]["economy"], ideology.score(snap(), [], GD)["axes"]["economy"])

    def test_void_events_ignored_and_bounds(self):
        ev = [events._ev("1850.1.1", 3, "x", "x", ["aggression"]) for _ in range(50)]
        hot = ideology.score(snap(), ev, GD)
        for e in ev:
            e["void"] = True
        self.assertGreater(hot["axes"]["foreign"], ideology.score(snap(), ev, GD)["axes"]["foreign"])
        self.assertTrue(all(-100 <= v <= 100 for v in hot["axes"].values()))

    def test_config_is_complete(self):
        w = ideology.load_weights()
        for law, v in w["laws"].items():
            self.assertTrue(set(v) <= set(ideology.AXES), law)
        self.assertTrue(all(len(a["at"]) == 5 for a in w["archetypes"]))
        tags = set(w["event_tags"]) | {"land_lost"}
        for o in oath.presets():
            for r in o["red"] + o["aim"]:
                self.assertTrue(oath.valid_rule(r, set(w["laws"]), tags), r)

    def test_leviathan_bounds(self):
        lv = leviathan.measure(snap(), [], GD)
        self.assertEqual(list(lv["parts"]), leviathan.PARTS)
        self.assertTrue(all(0 <= v <= 100 for v in lv["parts"].values()))


class WithData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(paths, "DATA_DIR", Path(self.tmp.name))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()


class Store(WithData):
    def test_rewind_voids_later_history(self):
        g = store.Game("p1")
        self.assertEqual(g.ingest(snap(), GD)["status"], "first")
        g.ingest(snap("1851.1.1"), GD)
        g.ingest(snap("1852.1.1", buildings={"1": {"building_steel_mill": [20, 10, 0]}}), GD)
        self.assertTrue(g.search("炼钢厂"))
        r = store.Game("p1").ingest(snap("1851.6.1"), GD)
        g = store.Game("p1")
        self.assertEqual((r["status"], g.date), ("rewind", "1851.6.1"))
        self.assertEqual(g.search("炼钢厂"), [])
        self.assertEqual([t["date"] for t in g.timeline], ["1850.1.1", "1851.1.1", "1851.6.1"])

    def test_same_save_twice(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        self.assertEqual(g.ingest(snap(), GD)["status"], "same")
        self.assertEqual(len(g.timeline), 1)

    def test_ids_unique_and_oath_rolls_back(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        g.swear(oath.presets()[0])
        g.ingest(snap("1851.1.1", buildings={"1": {"building_steel_mill": [10, 9, 0]}}), GD)
        self.assertEqual(g.oath["breaches"][0]["text"], "将民产收归国有")
        self.assertLessEqual(g.oath["credit"], 75)
        ids = [e["id"] for e in g.events]
        self.assertEqual(len(ids), len(set(ids)))
        g.ingest(snap("1850.1.1"), GD)
        self.assertEqual((g.oath["breaches"], g.oath["credit"]), ([], 100))

    def test_search_filters(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        g.ingest(snap("1851.5.1", buildings={"1": {"building_steel_mill": [20, 10, 0]}}), GD)
        self.assertTrue(g.search("炼钢厂", "营造", "1851", "1851"))
        self.assertFalse(g.search("炼钢厂", since="1852"))

    def test_report_escapes_html(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        g.note("君上", "<script>alert(1)</script>")
        h = report.render(g, GD)
        self.assertNotIn("<script>", h)

    def test_mcp_session(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        msgs = [{"id": 1, "method": "initialize", "params": {}}, {"method": "notifications/initialized"}, {"id": 2, "method": "tools/list"}]
        msgs += [{"id": 3 + i, "method": "tools/call", "params": {"name": n, "arguments": {"text": "一笔"} if n == "append_chronicle" else {}}}
                 for i, n in enumerate(mcp_server.TOOLS)]
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        inp = io.TextIOWrapper(io.BytesIO("\n".join(map(json.dumps, msgs)).encode()), encoding="utf-8")
        with mock.patch.object(sys, "stdin", inp), mock.patch.object(sys, "stdout", out), mock.patch.object(GameData, "load", return_value=GD):
            mcp_server.serve()
        out.seek(0)
        rs = [json.loads(x) for x in out]
        self.assertEqual(len(rs), 2 + len(mcp_server.TOOLS))
        self.assertFalse(any(r["result"].get("isError") for r in rs), rs)
        self.assertEqual(store.Game("p1").chronicle()[-1]["text"], "一笔")

    def test_fake_references_removed(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        g.ingest(snap("1851.5.1", buildings={"1": {"building_steel_mill": [20, 10, 0]}}), GD)
        n = g.events[-1]["id"]
        self.assertEqual(Brain.check_refs(g, f"真[#{n}]假[#999]混[#{n}、#998]"), f"真[#{n}]假混[#{n}]")

    def test_question_lookup(self):
        g = store.Game("p1")
        g.ingest(snap(), GD)
        self.assertIn("炼钢厂 10 级", Brain(GD)._lookup(g, "甲州有什么厂"))
        self.assertEqual(Brain(GD)._lookup(g, "你好"), "")


class Oath(unittest.TestCase):
    def test_bad_ai_rules_rejected(self):
        ok = {"type": "law_not", "laws": ["law_autocracy"], "text": "x"}
        self.assertTrue(oath.valid_rule(ok, {"law_autocracy"}, set()))
        for bad in ({**ok, "laws": ["law_fake"]}, {**ok, "laws": []}, {"type": "eval", "text": "x"}, {"type": "axis_min", "axis": "zzz", "value": 1, "text": "x"},
                    {"type": "axis_min", "axis": "economy", "value": "1", "text": "x"}, "nonsense"):
            self.assertFalse(oath.valid_rule(bad, {"law_autocracy"}, set()), bad)

    def test_standing_breach_counted_once(self):
        o = oath.swear(oath.presets()[0], "1850.1.1")
        for d in ("1850.7.1", "1851.1.1"):
            s = snap(d)
            oath.check(o, s, ideology.score(s, [], GD), [])
        self.assertEqual(len(o["breaches"]), 1)


def country(**kw):
    c = {"name": "某国", "pop": 5_000_000, "gdp": 1e7, "growth": .02, "gdp_pc": 2.0, "literacy": .4, "sol": 11, "food": .6, "unemployment": .02, "gini": .4,
         "industry": .2, "urban": .4, "tech": 60, "prestige": 100, "radicals": .05, "loyalists": .05, "waste": 0.0, "sol_10y": 10.5, "literacy_10y": .35}
    return {**c, **kw}


def nat(date="1850.1.1", **me):
    world = {"1": country(name="测试国", **me), "2": country(name="强国", gdp=5e7, industry=.3, urban=.6, tech=100, gdp_pc=4.0, literacy=.8, sol=18, prestige=900), "3": country(name="弱国", gdp=1e6, gdp_pc=1.0, literacy=.2, sol=8)}
    return snap(date, world=world, history={"levels": [], "gdp": 1e7, "yoy": .02})


class Nation(WithData):
    def test_growth_by_year_and_half(self):
        h = {"levels": [[1850, 0, 100], [1850, 1, 90], [1851, 0, 108], [1851, 1, 111]], "gdp": 113.4, "yoy": .1}
        g = nation.growth(h)
        self.assertEqual(g["years"], [[1850, .08]])
        self.assertEqual([r[:2] + [round(r[2], 3)] for r in g["halves"]], [[1850, 0, -.1], [1850, 1, .2], [1851, 0, .028]])
        self.assertEqual((g["ytd_year"], g["ytd"]), (1851, .05))

    def test_history_reads_weekly_series(self):
        weekly = [100 * 1.1 ** (i * 7 / 365) for i in range(157)]  # 1836.1.1 起三年，每年增一成
        t = {"sample_rate": 28, "channels": {"0": {"values": weekly}}}
        h = worldstats.history({"gdp": t, "avgsoltrend": t, "literacy": t}, "1838.12.29")
        for _, r in nation.growth(h)["years"]:
            self.assertAlmostEqual(r, .1, delta=.004)
        self.assertEqual([y for y, _ in nation.growth(h)["years"]], [1836, 1837])

    def test_gini(self):
        self.assertEqual(worldstats.gini([(1, 10), (1, 30)]), 0)
        self.assertAlmostEqual(worldstats.gini([(0, 99), (100, 1)]), .99, places=2)
        self.assertIsNone(worldstats.gini([]))

    def test_better_numbers_never_lower_the_score(self):
        base = nation.assess(nat())
        self.assertAlmostEqual(sum(i["max"] for i in base["items"].values()), 100, delta=.5)
        for k, v in dict(gdp=9e9, growth=.06, gdp_pc=6, literacy=.9, sol=20, unemployment=0, gini=.2, industry=.6, urban=.9, tech=150, radicals=0, loyalists=.3).items():
            self.assertGreater(nation.assess(nat(**{k: v}))["total"], base["total"], k)

    def test_missing_history_or_world(self):
        self.assertIsNone(nation.assess(snap()))
        n = nation.assess(nat(growth=None, sol_10y=None, literacy_10y=None, gini=None))
        self.assertTrue(0 <= n["total"] <= 100)

    def test_hdi_punishes_a_single_weak_leg(self):
        cfg = nation.config()
        self.assertLess(nation.hdi(6, .9, 6, cfg)["value"], nation.hdi(13, .6, 1.8, cfg)["value"])

    def test_change_is_recorded_and_readable(self):
        g = store.Game("p1")
        g.ingest(nat(), GD)
        r = g.ingest(nat("1851.1.1", gdp=1.2e7, sol=9, unemployment=.2, radicals=.3), GD)
        self.assertIn("growth_without_welfare", {t for e in r["events"] for t in e["tags"]})
        self.assertTrue(any("考课由" in e["text"] for e in r["events"]))
        self.assertIn("失业率 20.0%", digest.nation(g))
        self.assertIn("国势评分", Brain(GD)._lookup(g, "我们失业多少"))
        self.assertIn("国势", report.render(g, GD))


def eco(steel_out=100, steel=50, iron=40, jobs=5000):
    va = round((steel_out * steel - 60 * iron) * 52)
    return {"types": {"building_steel_mill": [va, jobs, {"1": steel_out, "0": -60}]}, "states": {"1": {"building_steel_mill": va}},
            "goods": {"0": [iron, 0, 60], "1": [steel, steel_out, 0]}, "names": ["iron", "steel"]}


class Economy(WithData):
    def test_volume_and_price_add_up(self):
        c = economy.compare(snap(economy=eco()), snap("1851.1.1", economy=eco(130, 45, 55)))
        self.assertAlmostEqual(c["volume"] + c["price"], c["delta"], delta=3)
        self.assertEqual(c["states"][0]["delta"], c["delta"])

    def test_cause_names_the_real_culprit(self):
        say = lambda **k: economy.cause(economy.compare(snap(economy=eco()), snap("1851.1.1", economy=eco(**k)))["types"][0], GD, {"0": "铁", "1": "钢"})  # noqa: E731
        self.assertIn("铁（所用）价涨，40 → 60", say(iron=60))
        self.assertIn("钢（所产）价跌", say(steel=30))
        self.assertIn("产量下降，工人减 0.2 万", say(steel_out=70, jobs=3000))

    def test_gdp_drop_is_recorded_with_its_cause_even_if_slow(self):
        g = store.Game("p1")
        st = snap()["stats"]
        for i, k in enumerate((1, .99, .98, .965)):  # 每月只跌一点
            g.ingest(snap(f"1850.{i + 1}.1", economy=eco(steel_out=100 * k), stats={**st, "gdp": 5e7 * k}), GD)
        hit = [e for e in g.events if "gdp_drop" in e["tags"]]
        self.assertEqual(len(hit), 1)
        self.assertIn("炼钢厂", hit[0]["text"])

    def test_unknown_period_is_admitted(self):
        g = store.Game("p1")
        g.ingest(snap(economy=eco()), GD)
        self.assertIn("无从比较", digest.economy(g, GD, "1840", "1841"))
        g.ingest(snap("1853.1.1", economy=eco(120)), GD)
        self.assertIn("不能当作该时段本身的缘由", digest.economy(g, GD, "1851", "1851"))
        self.assertNotIn("注意", digest.economy(g, GD, "1850.1.1", "1853.1.1"))

    def test_period_from_question(self):
        self.assertEqual(period("1892 年上半年为什么跌", 1893), ("1892.1.1", "1892.7.1"))
        self.assertEqual(period("去年怎么了", 1893), ("1892.1.1", "1893.1.1"))
        self.assertEqual(period("为什么跌", 1893), ("", ""))


class Cadence(WithData):
    def test_frequent_saves_do_not_change_the_story(self):
        """缓慢变化：每月存档与每半年存档应记下同样多次民情大变。"""
        def run(name, months):
            g = store.Game(name)
            for m in months:
                s = nat(f"{1850 + m // 12}.{m % 12 + 1}.1", sol=11 - m * .05)
                s["playthrough"] = name
                s["stats"].update(sol=11 - m * .05, radicals=100_000 + m * 40_000)
                g.ingest(s, GD)
            return [sum(t in e["tags"] for e in g.events) for t in ("radicals_up", "sol_down")]
        often, rare = run("a", range(25)), run("b", range(0, 25, 6))
        for x, y in zip(often, rare):
            self.assertTrue(y > 0 and abs(x - y) <= 1, (often, rare))

    def test_small_sales_do_not_pile_up(self):
        ev = lambda ds: [events._ev(d, 2, "经济", "x", ["privatize"]) for d in ds]  # noqa: E731
        monthly = ideology.score(snap("1851.1.1"), ev([f"1850.{m}.1" for m in range(1, 13)]), GD)["axes"]["economy"]
        half = ideology.score(snap("1851.1.1"), ev(["1850.6.1", "1850.12.1"]), GD)["axes"]["economy"]
        self.assertAlmostEqual(monthly, half, delta=3)


class Misc(unittest.TestCase):
    def test_json_extraction(self):
        self.assertEqual(_json('好的：```json\n{"a": 1}\n```'), {"a": 1})

    def test_env_has_no_api_key(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x", "CLAUDECODE": "1", "HTTPS_PROXY": "p"}):
            e = clean_env()
        self.assertNotIn("ANTHROPIC_API_KEY", e)
        self.assertNotIn("CLAUDECODE", e)
        self.assertEqual(e["HTTPS_PROXY"], "p")

    def test_guard_opens_once_per_game_session(self):
        n, seen = [], False
        for running in (False, True, True, False, True):
            seen = autostart.step(seen, running, lambda: n.append(1))
        self.assertEqual(len(n), 2)

    def test_many_writers_at_once(self):
        with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(8) as ex:
            f = Path(d) / "a.json"
            list(ex.map(lambda i: paths.write_json(f, {"i": i, "x": "字" * 20000}), range(60)))
            self.assertEqual(len(json.loads(f.read_text(encoding="utf-8"))["x"]), 20000)
            self.assertEqual([x.name for x in Path(d).iterdir()], ["a.json"])

    def test_png(self):
        self.assertTrue(png(2, 2, bytes(12)).startswith(b"\x89PNG"))

    def test_watcher_waits_until_file_is_stable(self):
        with tempfile.TemporaryDirectory() as d:
            f, got = Path(d) / "a.v3", []
            w = Watcher(lambda k, p: got.append(k), Path(d), parse=lambda p: {"ok": True, "snapshot": {}})
            f.write_bytes(b"1")
            w.poll()
            f.write_bytes(b"1234")
            os.utime(f, ns=(time.time_ns(), time.time_ns() + 10**9))
            w.poll()
            self.assertEqual(got, [])
            w.poll()
            self.assertEqual(got, ["parsing", "snapshot"])
            f.rename(Path(d) / "a_1.v3")  # 存档轮换改名，不应重复处理
            w.poll()
            w.poll()
            self.assertEqual(len(got), 2)

    def test_watcher_gives_up_after_three_failures(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.v3").write_bytes(b"x")
            got = []
            w = Watcher(lambda k, p: got.append(k), Path(d), parse=lambda p: {"ok": False, "error": "坏"})
            for _ in range(8):
                w.poll()
            self.assertEqual((got.count("parsing"), got.count("problem")), (3, 1))


@unittest.skipUnless((ROOT / "samples" / "qing_1893.v3").exists(), "没有样本存档")
class RealSaves(unittest.TestCase):
    def test_text_and_zip_give_same_snapshot(self):
        with ThreadPoolExecutor(2) as ex:
            a, b = ex.map(lambda n: parse_in_child(ROOT / "samples" / n), ("qing_1893.v3", "ziptext_1893.v3"))
        self.assertTrue(a["ok"] and b["ok"], (a.get("error"), b.get("error")))
        a, b = a["snapshot"], b["snapshot"]
        self.assertEqual(a["laws"], b["laws"])
        self.assertEqual(a["player"]["name"], "大清")
        self.assertEqual(sum(v["pop"] for v in a["states"].values()), a["stats"]["pop"])
        total = sum(v[0] for v in a["economy"]["types"].values())  # 逐业重算的 GDP 须与游戏显示的相近
        self.assertAlmostEqual(total / a["stats"]["gdp"], 1, delta=.03)
        self.assertEqual(a["economy"]["names"][24], "coal")
        me = a["world"][str(a["player"]["id"])]  # 逐组汇总须与游戏自己的统计相符
        self.assertAlmostEqual(me["pop"] / a["stats"]["pop"], 1, delta=.001)
        work = a["stats"]["unemployed"] / me["unemployment"]
        self.assertAlmostEqual(work / 171_745_605, 1, delta=.002)
        self.assertEqual([y for y, _ in nation.growth(a["history"])["years"]], list(range(1836, 1893)))

    def test_binary_save_is_converted(self):
        f = ROOT / "save-backup" / "autosave_exit.v3"  # 与文本样本是同一天
        if not (f.exists() and melt.available()):
            self.skipTest("没有二进制样本或对照表")
        with ThreadPoolExecutor(2) as ex:
            a, b = ex.map(parse_in_child, (f, ROOT / "samples" / "ziptext_1893.v3"))
        self.assertTrue(a["ok"] and b["ok"], (a.get("error"), b.get("error")))
        a, b = a["snapshot"], b["snapshot"]
        for k in ("date", "laws", "igs", "government", "states", "treaties", "techs", "institutions"):
            self.assertEqual(a[k], b[k], k)
        self.assertEqual(a["stats"]["pop"], b["stats"]["pop"])
        for k in ("income", "expense", "money"):  # 两份由不同版本的游戏写出，收支本就差千分之几
            self.assertAlmostEqual(a["budget"][k] / b["budget"][k], 1, delta=.01)

    def test_binary_save_without_table_is_refused_politely(self):
        f = next((x for x in sorted((ROOT / "save-backup").glob("*.v3"))), None)
        if f is None:
            self.skipTest("没有二进制样本")
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, VIC3_HISTORIAN_DATA=d):
            r = parse_in_child(f)
        self.assertTrue(r["binary"])
        self.assertIn("对照表", r["error"])


if __name__ == "__main__":
    unittest.main()
