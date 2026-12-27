"""户部 mod 的静态检查，几秒跑完，先过这一关再开游戏。

用法：python -X utf8 tools/hubu_lint.py [--mod hubu] [--with 另一个] [--only market] [--no-hint] [--no-spec]
  --only   只看文件名里带这几个字的（可多个）
错 = 必须改；提示 = 看一眼，未必有错；待办 = 规格里要求、还没人实现的，和代价表里标明“待补”的。
新增的 hb_act_* hb_do_* 与事件选项须先在 design/代价表.md 登记，并把后果写进挂着的说明，否则算错。说明里不写“代价：”三字。有“错”时退出码为 1。
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "design" / "户部规格.md"
COSTS = "代价表*.md"  # 在 design 里；凡改必有代价，见规格第 13 节
LABEL = re.compile(r"代价：|中饱")  # 后果直接写，不挂名目；私吞的叫贪墨。见 tools/hubu_text.py
GAME = Path(os.environ.get("VIC3_DIR", "D:/steam/steamapps/common/Victoria 3")) / "game"
BOM = b"\xef\xbb\xbf"
KINDS = {"scripted_effects": "effect", "scripted_triggers": "trigger", "script_values": "value", "static_modifiers": "modifier",
         "on_actions": "on_action", "scripted_guis": "sgui", "customizable_localization": "custom", "journal_entries": "je",
         "scripted_buttons": "button", "messages": "message", "decisions": "decision"}
KIND_CN = {"effect": "效果", "trigger": "触发器", "value": "数值", "modifier": "修正", "on_action": "on_action", "sgui": " scripted_gui",
           "custom": "自定义文本", "je": "日志", "button": "日志按钮", "event": "事件", "message": "通知", "decision": "决议"}
VAR_WRITE = {"set_variable", "set_global_variable", "set_local_variable"}
VAR_CHANGE = {"change_variable", "change_global_variable", "change_local_variable", "clamp_variable", "clamp_global_variable",
              "clamp_local_variable", "round_variable", "round_global_variable", "round_local_variable"}
VAR_READ = {"has_variable", "has_global_variable", "has_local_variable"}
VAR_NAME = VAR_WRITE | VAR_CHANGE | VAR_READ | {"remove_variable", "remove_global_variable", "remove_local_variable"}
MATH = {"value", "add", "subtract", "multiply", "divide", "modulo", "min", "max", "multiplier", "days", "weeks", "months", "years"}
LOC_KEYS = {"custom_tooltip", "text", "title", "desc", "flavor", "localization_key", "tooltip", "first_valid_desc"}
MOD_KEYS = {"has_modifier", "remove_modifier"}
SCOPE_SAVE = {"save_scope_as", "save_temporary_scope_as", "save_scope_value_as", "save_temporary_scope_value_as"}
FREE = {"namespace", "scope", "type", "datacontext"}  # 取值不必在 mod 里有定义
TOKEN = re.compile(r'#[^\n]*|"((?:[^"\\\n]|\\.)*)"|([{}])|(<=|>=|!=|\?=|==|[=<>])|([^\s{}=<>!?"#]+)|(\n)|(")')
VARREF = re.compile(r"(?:^|[.\s])(?:global_|local_)?var:([\w$]+)")
CALLS = [("var", re.compile(r"(?:\bVar|GetGlobalVariable|GetVariable)\(\s*'([^']+)'")), ("sgui", re.compile(r"GetScriptedGui\(\s*'([^']+)'")),
         ("value", re.compile(r"ScriptValue\(\s*'([^']+)'")), ("loc", re.compile(r"(?<!\w)Localize\(\s*'([^']+)'")),
         ("custom", re.compile(r"(?:GetCustom|Custom|Custom2)\(\s*'([^']+)'"))]
# 规格第 1 节实测不存在的数值名
ABSENT = {"treasury", "money", "expenses", "debt", "interest_rate", "population", "unemployment", "max_credit"}


class Node:
    __slots__ = ("key", "op", "val", "line", "quoted")

    def __init__(self, key, op, val, line, quoted=False):
        self.key, self.op, self.val, self.line, self.quoted = key, op, val, line, quoted

    @property
    def kids(self):
        return self.val if isinstance(self.val, list) else []

    def get(self, key):
        return next((k.val for k in self.kids if k.key == key), None)


def parse(text: str, err) -> list[Node]:
    """容错解析；括号不配时报出行号，尽量继续。"""
    toks, line = [], 1
    for m in TOKEN.finditer(text):
        s, br, op, word, nl, bad = m.groups()
        if nl:
            line += 1
        elif bad:
            err(line, "引号没有配对")
        elif br or op:
            toks.append((br or "op", op, line))
        elif s is not None:
            toks.append(("str", s, line))
        elif word:
            toks.append(("word", word, line))
    root: list[Node] = []
    stack, cur, i = [], root, 0

    def push(node):
        cur.append(node)
    while i < len(toks):
        t, v, ln = toks[i]
        i += 1
        if t == "}":
            if not stack:
                err(ln, "多出一个 }")
                continue
            cur, _ = stack.pop()
        elif t == "{":
            n = Node(None, "=", [], ln)
            push(n)
            stack.append((cur, ln))
            cur = n.val
        elif t == "op":
            err(ln, f"多余的 {v}")
        elif i < len(toks) and toks[i][0] == "op":
            op = toks[i][1]
            i += 1
            if i >= len(toks) or toks[i][0] in ("}", "op"):
                err(ln, f"{v} {op} 后面没有内容")
                continue
            t2, v2, l2 = toks[i]
            i += 1
            if t2 == "{":
                n = Node(v, op, [], ln)
                push(n)
                stack.append((cur, ln))
                cur = n.val
            elif v2 in ("hsv", "rgb", "hsv360") and i < len(toks) and toks[i][0] == "{":
                pass  # 颜色：后面的花括号当作无名块
            else:
                push(Node(v, op, v2, ln, t2 == "str"))
        else:
            push(Node(None, "=", v, ln, t == "str"))
    for _, ln in stack:
        err(ln, "这里的 { 没有配对的 }")
    return root


def number(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def spec() -> dict:
    """从规格里读出变量、范围、效果、按钮、文件。hubu_log.py 也用。"""
    out = {"vars": {}, "calls": {}, "files": []}
    if not SPEC.exists():
        return out
    text = SPEC.read_text(encoding="utf-8-sig")
    three = text.split("## 3.")[1].split("## 4.")[0]
    num = r"[−\-]?\d+(?:\.\d+)?"
    for row in three.splitlines():
        cell = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cell) != 4 or "hb_" not in cell[0]:
            continue
        names, rng, who = cell[0].split("：")[-1].split(), re.match(rf"({num})[–~]({num})", cell[2]), cell[3]
        span = tuple(float(x.replace("−", "-")) for x in rng.groups()) if rng else None
        for n in names:
            if n.startswith("hb_h_"):
                for s in re.search(r"：([a-z ]+)$", cell[1]).group(1).split():
                    out["vars"][f"hb_h_{s}_1"] = out["vars"][f"hb_h_{s}_24"] = (None, who, "序列")
            elif n == "hb_r_xxx":
                out["vars"]["hb_r_*"] = (None, who, "奏报")
            elif re.fullmatch(r"hb_\w+", n):
                out["vars"][n] = (span, who, cell[1][:20])
    for n in re.findall(r"`?(hb_shock_\w+)`?", three):
        out["vars"][n] = (None, "内核", "冲击接口")
    flow = text.split("## 4.")[1].split("## 5.")[0]
    for n in re.findall(r"`(hb_[a-z_]+)`", flow):
        if n != "hb_stubs":
            out["calls"][n] = ("effect", "每月次序")
    five = text.split("## 5.")[1].split("## 6.")[0]
    lst = five.split("清单：")[-1]
    for part, who in re.findall(r"([a-z_ ]+)（(\S+?)）", lst):
        for n in part.split():
            out["calls"][f"hb_act_{n}"], out["calls"][f"hb_can_{n}"] = ("effect", who), ("trigger", who)
    return out


def vocabulary() -> tuple[set, set]:
    """原版脚本里出现过的词、原版的文字键。第一次约十几秒，存进 data/ 后很快。"""
    cache = ROOT / "data" / "vanilla_words.json"
    try:
        d = json.loads(cache.read_text(encoding="utf-8"))
        return set(d["words"]), set(d["loc"])
    except (OSError, ValueError, KeyError):
        pass
    if not GAME.exists():
        return set(), set()
    words, loc = set(), set()
    for sub in ("common", "events"):
        for p in (GAME / sub).rglob("*.txt"):
            if sub == "common" and p.parts[-2] == "history":
                continue
            words.update(re.findall(r"[A-Za-z_]\w*", re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8-sig", errors="replace"))))
    docs = ROOT / "data" / "engine_docs.txt"
    if docs.exists():
        words.update(re.findall(r"[a-z_]\w{2,}", docs.read_text(encoding="utf-8", errors="replace")))
    for p in (GAME / "localization" / "simp_chinese").rglob("*.yml"):
        loc.update(re.findall(r"(?m)^\s+([\w.\-]+):", p.read_text(encoding="utf-8-sig", errors="replace")))
    try:
        cache.parent.mkdir(exist_ok=True)
        tmp = cache.with_suffix(f".{os.getpid()}")
        tmp.write_text(json.dumps({"words": sorted(words), "loc": sorted(loc)}), encoding="utf-8")
        tmp.replace(cache)
    except OSError:
        pass
    return words, loc


class Lint:
    def __init__(self, mod: Path):
        self.mod, self.out = mod, defaultdict(list)
        self.defs: dict[str, dict[str, tuple]] = defaultdict(dict)   # kind -> name -> (file, line, node)
        self.trees: dict[str, list[Node]] = {}
        self.loc: dict[str, tuple] = {}
        self.refs = []                          # (kind, name, file, line, 所在定义)
        self.sets, self.changes, self.reads = defaultdict(list), defaultdict(list), defaultdict(list)
        self.args = defaultdict(lambda: defaultdict(set))  # 带参数的效果：名 -> 参数 -> {(值, 调用者)}
        self.floors, self.scopes, self.lists, self.divs = {}, set(), set(), []
        self.raw_values = []                    # (变量名, 取值, 所在定义)
        self.words, self.vloc = vocabulary()

    def say(self, level, file, line, text):
        row = (level, line, text)
        if row not in self.out[file]:
            self.out[file].append(row)

    # ---------- 读入 ----------
    def load(self):
        for p in sorted(self.mod.rglob("*")):
            if not p.is_file():
                continue
            f = p.relative_to(self.mod).as_posix()
            if p.suffix == ".json":
                try:
                    json.loads(p.read_bytes().decode("utf-8-sig"))
                except ValueError as e:
                    self.say("错", f, 0, f"JSON 有误：{e}")
                continue
            if p.suffix not in (".txt", ".gui", ".yml"):
                continue
            raw = p.read_bytes()
            if not raw.startswith(BOM):
                self.say("错", f, 0, "缺 BOM（要存成 UTF-8 with BOM）")
            elif raw.startswith(BOM * 2):
                self.say("错", f, 0, "BOM 重复了两次")
            try:
                text = raw.decode("utf-8-sig").lstrip("\ufeff").replace("\r\n", "\n")
            except UnicodeDecodeError as e:
                self.say("错", f, raw[:e.start].count(b"\n") + 1, "不是 UTF-8 编码")
                continue
            if p.suffix == ".yml":
                self.load_loc(f, p.name, text)
                continue
            tree = parse(text, lambda ln, t, f=f: self.say("错", f, ln, t))
            self.trees[f] = tree
            bad = [i for i, s in enumerate(text.split("\n"), 1) if re.match(r" +\S", s) and not s.strip().startswith("#")]
            if bad:
                self.say("提示", f, bad[0], f"用空格缩进了 {len(bad)} 行，规格要 Tab")
            self.define(f, tree)

    def load_loc(self, f, name, text):
        lang = re.search(r"_(l_\w+)\.yml$", name)
        if not lang:
            self.say("错", f, 0, "文件名须以 _l_simp_chinese.yml 结尾")
        rows = text.split("\n")
        head = next((i for i, s in enumerate(rows) if s.strip() and not s.strip().startswith("#")), 0)
        if not re.fullmatch(r"l_\w+:\s*", rows[head]) or lang and rows[head].strip() != lang.group(1) + ":":
            self.say("错", f, head + 1, "首行须是 l_simp_chinese:，且与文件名一致")
        for i, s in enumerate(rows, 1):
            if i <= head + 1 or not s.strip() or s.strip().startswith("#"):
                continue
            m = re.match(r'(\s*)([\w.\-]+):(\d*)\s*"(.*)"\s*(?:#.*)?$', s)
            if not m:
                self.say("错", f, i, f"格式不对，应为 ' 键: \"文字\"'：{s.strip()[:40]}")
                continue
            if "\t" in m.group(1) or not m.group(1):
                self.say("错", f, i, "行首须是空格，不能是 Tab 或顶格")
            key, val = m.group(2), m.group(4)
            if key in self.loc:
                self.say("错", f, i, f"文字键 {key} 重复，另一处在 {self.loc[key][0]}:{self.loc[key][1]}")
            self.loc[key] = (f, i, val)
            if val.count("[") != val.count("]"):
                self.say("错", f, i, f"{key} 的方括号没配对")
            opened, closed = len(re.findall(r"#[A-Za-z][\w;:,.]* ", val)), val.count("#!")
            if opened != closed:
                self.say("提示", f, i, f"{key} 的 #格式 与 #! 数目不等（{opened} 对 {closed}）")
            if val.count("$") % 2:
                self.say("错", f, i, f"{key} 的 $ 没配对")
            for k in re.findall(r"\$([\w.\-]+?)(?:\|[^$]*)?\$", val):
                if k.lower().startswith("hb_"):
                    self.refs.append(("loc", k, f, i, None))
            self.strings(val, f, i, None)

    def define(self, f, tree):
        part = f.split("/")
        kind = KINDS.get(part[1]) if part[0] == "common" and len(part) > 2 else "event" if part[0] == "events" else None
        ns = {n.val for n in tree if n.key == "namespace"} if kind == "event" else set()
        if kind == "event" and tree and not ns:
            self.say("错", f, 1, "事件文件缺 namespace")
        if kind is None and part[0] == "common":  # 如自己声明的修正类型
            self.words.update(n.key for n in tree if n.key)
        for n in tree:
            if kind is None or n.key is None or n.key == "namespace" or n.key.startswith("@"):
                continue
            if kind == "event":
                if n.key.rsplit(".", 1)[0] not in ns:
                    self.say("错", f, n.line, f"事件 {n.key} 不在本文件的 namespace 里")
            if kind != "value" and isinstance(n.val, str):  # 引擎读到这里就乱，后面整份作废
                self.say("错", f, n.line, f"最外层散着一行 {n.key} = {n.val}")
            old = self.defs[kind].get(n.key)
            if old and (kind != "on_action" or n.key.startswith("hb")):
                stub = "hb_stubs" in f or "hb_stubs" in old[0]
                if stub:  # 算在空壳文件头上，别让写好的人背错
                    here, there = ((f, n.line), old) if "hb_stubs" in f else (old, (f, n.line))
                    self.say("错", here[0], here[1], f"空壳 {n.key} 该删了，正本在 {there[0]}")
                else:
                    self.say("错", f, n.line, f"{KIND_CN[kind]} {n.key} 重复定义，另一处在 {old[0]}:{old[1]}")
                if "hb_stubs" in f:
                    continue
            self.defs[kind][n.key] = (f, n.line, n)
            if not n.key.startswith(("hb_", "hb.")) and kind != "on_action" and "hubu" in self.mod.name:
                same = "，原版有同名的，会被覆盖" if n.key in self.words else ""
                self.say("提示", f, n.line, f"{KIND_CN[kind]} {n.key} 没有 hb_ 前缀{same}")
        for a, b in (("effect", "trigger"),):
            for n in tree:
                other = {"effect": "trigger", "trigger": "effect"}.get(kind)
                if other and n.key in self.defs[other]:
                    self.say("提示", f, n.line, f"{n.key} 同时是效果和触发器，容易混")

    # ---------- 逐句看 ----------
    def strings(self, s, f, line, owner):
        for kind, rx in CALLS:
            for name in rx.findall(s):
                if kind == "var":
                    self.reads[(name, owner)].append((f, line))
                elif kind != "loc" or name.lower().startswith("hb"):
                    self.refs.append((kind, name, f, line, owner))
        for name in VARREF.findall(s):
            self.reads[(name, owner)].append((f, line))

    def scan(self):
        for f, tree in self.trees.items():
            if f.startswith("gui/"):
                if "scripted_widgets" not in f:
                    self.walk_gui(f, tree)
                continue
            for n in tree:
                if f.startswith("common/defines"):
                    continue
                if f.startswith("events/") and n.key == "namespace":
                    continue
                self.walk(f, n.kids, n.key, n.key, 0)
                if "/script_values/" in f and not isinstance(n.val, list):
                    self.value(f, n, n.key)
                if "/static_modifiers/" in f:
                    self.refs.append(("loc", n.key, f, n.line, None))
                    for k in n.kids:
                        if re.fullmatch(r"goods_input_\w+_mult", k.key or ""):
                            self.say("错", f, k.line, f"{k.key} 不存在（规格第 1 节实测）")

    def walk_gui(self, f, nodes):
        for n in nodes:
            if isinstance(n.val, list):
                self.walk_gui(f, n.val)
                continue
            s = str(n.val)
            self.strings(s, f, n.line, None)
            if n.key in ("text", "tooltip", "title", "raw_tooltip") and re.fullmatch(r"hb[\w.\-]+", s, re.I) and n.key != "raw_tooltip":
                self.refs.append(("loc", s, f, n.line, None))

    def value(self, f, n, owner):
        """一个作数值用的取值。"""
        s = str(n.val)
        if s in ABSENT:
            self.say("错", f, n.line, f"{s} 不能当数值读（规格第 1 节实测不存在）")
        if re.fullmatch(r"hb_[\w$]+", s) and not n.quoted:
            self.refs.append(("value", s, f, n.line, owner))

    def walk(self, f, nodes, parent, owner, depth, inert=False):
        prev = None
        for n in nodes:
            k, v = n.key, n.val
            if k is None:
                if isinstance(v, list):
                    self.walk(f, v, parent, owner, depth + 1, inert)
                elif parent in ("on_actions", "random_on_actions"):
                    if v.startswith("hb"):
                        self.refs.append(("on_action", v, f, n.line, owner))
                elif parent in ("events", "random_events") and "." in v:
                    self.refs.append(("event", v, f, n.line, owner))
                else:
                    self.strings(str(v), f, n.line, owner)
                continue
            if k in ("else", "else_if") and prev not in ("if", "else_if"):
                self.say("错", f, n.line, f"{k} 前面没有紧挨着的 if")
            prev = k
            self.strings(k, f, n.line, owner)
            if k.startswith("ordered_") and isinstance(v, list) and any(c.key == "order_by" for c in v) and not any(c.key in ("position", "max") for c in v):
                self.say("错", f, n.line, f"{k} 没写 position 或 max：会把所有对象从头走到尾，存下来的是排最末的那个")
            scalar = not isinstance(v, list)
            if not scalar and n.op == "=" and re.match(r"(var|local_var|global_var|scope):", k) and any(c.key in MATH - {"days", "weeks", "months", "years"} for c in v):
                self.say("错", f, n.line, f"{k} = {{ 算式 }}：等号后的花括号会被当成触发器读，先 set_local_variable 算好再比")
            if scalar:
                self.strings(str(v), f, n.line, owner)
            # 变量的读写
            if k in VAR_NAME:
                name = v if scalar else n.get("name")
                if isinstance(name, str):
                    where = self.sets if k in VAR_WRITE else self.changes if k in VAR_CHANGE else self.reads if k in VAR_READ else None
                    if where is not None:
                        where[(name, owner)].append((f, n.line))
                    if k.startswith("clamp") and (number(n.get("min")) or 0) > 0:
                        self.floors[name] = number(n.get("min"))
                    if k in VAR_WRITE:
                        self.raw_values.append((name, "1" if scalar else n.get("value"), owner))
                elif not scalar:
                    self.say("错", f, n.line, f"{k} 没写 name")
                for c in n.kids:
                    if c.key != "name":
                        self.walk(f, [c], "value", owner, depth + 1, inert)
                continue
            if re.fullmatch(r"(add_to|remove_from|clear|is_target_in)_(global_|local_)?variable_list", k) or k == "variable":
                name = v if scalar else n.get("name")
                if isinstance(name, str) and k.startswith("add_to"):
                    self.lists.add(name)
                elif isinstance(name, str) and name.startswith("hb"):
                    self.refs.append(("list", name, f, n.line, owner))
                self.walk(f, [c for c in n.kids if c.key != "name"], k, owner, depth + 1, inert)
                continue
            if k in SCOPE_SAVE:
                name = v if scalar else n.get("name")
                self.scopes.add(name)
                self.walk(f, [c for c in n.kids if c.key != "name"], k, owner, depth + 1, inert)
                continue
            if k == "divide":
                self.divs.append((n, f, owner))
            # 修正、事件、on_action、文字
            if k == "add_modifier":
                name = v if scalar else n.get("name")
                if isinstance(name, str) and name.startswith("hb"):
                    self.refs.append(("modifier", name, f, n.line, owner))
                self.walk(f, [c for c in n.kids if c.key != "name"], "value", owner, depth + 1, inert)
                continue
            if k in MOD_KEYS and scalar:
                if v.startswith("hb"):
                    self.refs.append(("modifier", v, f, n.line, owner))
                continue
            if k == "trigger_event":
                name = v if scalar else n.get("id")
                on = None if scalar else n.get("on_action")
                if isinstance(name, str):
                    self.refs.append(("event", name, f, n.line, owner))
                if isinstance(on, str) and on.startswith("hb"):
                    self.refs.append(("on_action", on, f, n.line, owner))
                continue
            if scalar and (k in LOC_KEYS or k == "name" and parent == "option") and re.fullmatch(r"[\w.\-$]+", v):
                if k in ("title", "desc", "flavor", "name") or v.lower().startswith("hb"):
                    self.refs.append(("loc", v, f, n.line, owner))
                continue
            # 调用
            if re.fullmatch(r"hb_[\w$]+", k):
                self.refs.append(("call" if n.op == "=" else "value", k, f, n.line, owner))
                if not scalar:
                    for c in v:
                        if c.key and not isinstance(c.val, list):
                            self.args[k][c.key].add((c.val, owner))
                            self.strings(str(c.val), f, c.line, owner)
                    self.walk(f, [c for c in v if isinstance(c.val, list)], k, owner, depth + 1, inert)
                continue
            if scalar and (k in MATH or n.op != "="):
                self.value(f, n, owner)
            elif scalar and re.fullmatch(r"hb_[\w$]+", v) and k not in FREE and not n.quoted:
                self.refs.append(("any", v, f, n.line, owner))
            if (self.words and "events/" not in f and re.fullmatch(r"[a-z_][a-z_0-9]*", k) and k not in self.words
                    and not (re.match(r"(every|any|random|ordered)_", k) and any(p + k.split("_", 1)[1] in self.words for p in ("every_", "any_", "random_", "ordered_")))
                    and k not in self.scopes and not k.startswith("hb")):
                self.say("提示", f, n.line, f"原版和引擎说明里都没见过 {k}，是不是拼错了")
            if not scalar:
                self.walk(f, v, k, owner, depth + 1, inert)

    # ---------- 参数展开 ----------
    def expand(self, name, owner, depth=0) -> set[str]:
        """把 hb_h_$S$_1 按各处调用时给的参数展开；展不开的留作通配 *。"""
        params = re.findall(r"\$(\w+)\$", name)
        if not params:
            return {name.replace("$", "*")}
        choice = []
        for p in dict.fromkeys(params):
            vals = set()
            if depth < 6:
                for v, who in self.args.get(owner, {}).get(p, ()):
                    vals |= self.expand(v, who, depth + 1)
            choice.append([(p, v) for v in (vals or {"*"})])
        out = set()
        for combo in itertools.islice(itertools.product(*choice), 2000):
            s = name
            for p, v in combo:
                s = s.replace(f"${p}$", v)
            out.add(s)
        return out

    def table(self, raw) -> dict[str, list]:
        out = defaultdict(list)
        for (name, owner), at in raw.items():
            for n in self.expand(name, owner):
                out[n] += at
        return out

    # ---------- 结论 ----------
    def borrow(self, mod: Path):
        """借用同时加载的另一个 mod 的定义与读写记录。"""
        b = Lint(mod)
        b.load()
        b.scan()
        for kind, names in b.defs.items():
            self.defs[kind] = {**names, **self.defs[kind]}
        self.loc = {**b.loc, **self.loc}
        for mine, theirs in ((self.sets, b.sets), (self.changes, b.changes), (self.reads, b.reads)):
            for n, at in theirs.items():
                mine[n].extend(at)
        for n, args in b.args.items():
            for k, v in args.items():
                self.args[n][k] |= v
        self.floors = {**b.floors, **self.floors}
        self.scopes |= b.scopes
        self.lists |= b.lists
        self.raw_values += b.raw_values

    def shared_text(self):
        """事件的标题、正文、按语不能与选项共用一个文字键：选项的字会盖掉正文，游戏不报错。"""
        def keys(n):
            return [n.val] if isinstance(n.val, str) else [k for x in n.kids if x.key != "trigger" for k in keys(x)]

        for f, tree in self.trees.items():
            if not f.startswith("events/"):
                continue
            for ev in tree:
                used = {k: x.key for x in ev.kids if x.key in ("title", "desc", "flavor") for k in keys(x)}
                for o in ev.kids:
                    if o.key == "option" and isinstance(o.get("name"), str) and o.get("name") in used:
                        self.say("错", f, o.line, f"选项 {o.get('name')} 与本事件的 {used[o.get('name')]} 共用一个文字键，正文会被选项的字盖掉")

    def braced_args(self):
        """给自写效果传参，实参不能是花括号算式：编译会失败，后面的语句全不执行（实机坐实）。触发器未验，只提示。"""
        def dollar(n):
            return any("$" in str(x) for x in (n.key, n.val) if isinstance(x, str)) or any(map(dollar, n.kids))

        def look(f, n):
            for k in n.kids:
                kind = next((x for x in ("effect", "trigger") if k.key in self.defs[x]), None)
                if kind and any(x.key for x in k.kids) and not dollar(self.defs[kind][k.key][2]):
                    self.say("错", f, k.line, f"{k.key} 里没有 $参数$，却给它传了参数，整句不会执行。改成 = yes")
                for a in k.kids if kind else ():
                    if isinstance(a.val, list) and a.key:
                        self.say("错" if kind == "effect" else "提示", f, a.line, f"给 {k.key} 传的 {a.key} 是花括号算式，编译会失败。先用 set_local_variable 算好，再传 local_var:名")
                look(f, k)

        for f, tree in self.trees.items():
            for n in tree:
                look(f, n)

    def judge(self):
        self.shared_text()
        self.braced_args()
        sets, changes, reads = self.table(self.sets), self.table(self.changes), self.table(self.reads)
        self.written, self.read, self.changed = sets, reads, changes
        self.values, self.lows = defaultdict(list), {}
        for name, v, owner in self.raw_values:
            for n in self.expand(name, owner):
                self.values[n].append((v if v is not None else "1", owner))

        def known(name, pool):
            if name in pool:
                return True
            return any("*" in p and re.fullmatch(re.escape(p).replace(r"\*", r"\w*"), name) for p in pool) or \
                "*" in name and any(re.fullmatch(re.escape(name).replace(r"\*", r"\w*"), p) for p in pool)
        miss = defaultdict(list)  # 编号的一串（hb_h_x_1…24）并成一条
        for n, at in reads.items():
            if n.startswith("hb") and not known(n, sets):
                miss[at[0][0], re.sub(r"\d+", "#", n), known(n, changes)].append((at[0][1], n, len(at)))
        for (f, _, half), rows in miss.items():
            rows.sort()
            k = sum(r[2] for r in rows)
            self.say("错", f, rows[0][0], f"读了变量 {rows[0][1]}{f' 等 {len(rows)} 个编号' if len(rows) > 1 else ''}，但没有人 set{'，只有人 change' if half else ''}"
                     + (f"（共 {k} 处）" if k > 1 else ""))
        for n, at in changes.items():
            if n.startswith("hb") and not known(n, sets):
                self.say("错", *at[0], f"改了变量 {n}，但没有人 set 过它")
        idle, contract = defaultdict(list), spec()["vars"]  # 契约里的变量本就给别人读，不算
        for n, at in sets.items():
            if n.startswith("hb") and not known(n, reads) and n not in contract and not n.startswith(("hb_shock", "hb_r_", "hb_h_")):
                idle[at[0][0], "变量写了没人读"].append((at[0][1], n))

        d = self.defs
        names = {k: set(v) for k, v in d.items()}
        every = set().union(*names.values()) if names else set()
        get = lambda k: names.get(k, set())  # noqa: E731
        for kind, name, f, ln, owner in self.refs:
            for n in self.expand(name, owner):
                if n == "*":
                    continue
                if kind == "call":
                    if not known(n, get("effect") | get("trigger") | get("value")):
                        self.say("错", f, ln, f"调用了 {n}，没有这个效果或触发器")
                elif kind == "loc":
                    if n not in self.loc and n not in self.vloc and "*" not in n:
                        self.say("错", f, ln, f"缺文字键 {n}")
                elif kind == "list":
                    if not known(n, self.lists) and not known(n, sets):
                        self.say("提示", f, ln, f"名单 {n} 没有人往里加过")
                elif kind == "any":
                    if n not in self.scopes and not known(n, every | set(sets) | set(self.loc)):
                        self.say("提示", f, ln, f"不认得 {n}（没有这个名字的定义、变量或文字）")
                elif kind == "value":
                    if not known(n, get("value")) and n not in self.scopes:
                        self.say("错", f, ln, f"把 {n} 当数值用，但 script_values 里没有" + ("；变量要写成 var:" + n if known(n, sets) else ""))
                elif kind == "event" and not n.startswith("hb") or kind == "sgui" and not n.startswith("hb"):
                    continue
                elif kind == "custom" and not n.startswith("hb"):
                    continue
                elif not known(n, get(kind)):
                    self.say("错", f, ln, f"没有{KIND_CN[kind]} {n}")
        used = {n for kind, name, _, _, o in self.refs for n in self.expand(name, o)}
        for kind in ("effect", "trigger", "value", "modifier", "event", "on_action"):
            for n, (f, ln, _) in d.get(kind, {}).items():
                if n.startswith("hb") and not known(n, used) and n not in ("hb_month",) and "hb_stubs" not in f:
                    idle[f, f"{KIND_CN[kind]}没有被用到"].append((ln, n))
        for (f, what), rows in idle.items():
            self.say("提示", f, min(rows)[0], f"{what} {len(rows)} 个：{' '.join(n for _, n in sorted(rows)[:12])}{' ……' if len(rows) > 12 else ''}")
        for n, f, owner in self.divs:
            why = self.unsafe(n.val, owner)
            if why:
                self.say("提示", f, n.line, f"除数{why}，没有下限保护")

    def unsafe(self, v, owner) -> str | None:
        """除数是否可能为零。返回说明，安全则为 None。"""
        lo = self.low(v, owner)
        if lo is not None and lo > 0:
            return None
        return " 是算式，算不出它总大于 0" if isinstance(v, list) else "是 0" if number(v) == 0 else f" {v}"

    def low(self, v, owner) -> float | None:
        """一个取值的下限；说不准则为 None。按引擎的次序从上往下算，min 即下限。"""
        if isinstance(v, list):
            lo = 0.0
            for c in v:
                if c.key not in MATH:
                    if c.key in ("if", "else_if", "else") or c.key and isinstance(c.val, list):
                        lo = None  # 有分支或循环，不细算
                    continue
                x = self.low(c.val, owner)
                if c.key == "value":
                    lo = x
                elif c.key == "min":
                    lo = x if lo is None else lo if x is None else max(lo, x)
                elif c.key == "max":
                    lo = lo if lo is None or x is None else min(lo, x)
                elif lo is None or x is None:
                    lo = None
                elif c.key == "add":
                    lo += x
                elif c.key == "subtract":
                    lo = lo - number(c.val) if not isinstance(c.val, list) and number(c.val) is not None else None
                elif c.key == "multiply":
                    lo = lo * x if lo >= 0 and x >= 0 else None
                elif c.key == "divide":
                    k = None if isinstance(c.val, list) else number(c.val)
                    lo = lo / k if k and k > 0 else 0.0 if lo >= 0 and x > 0 else None
            return lo
        x = number(v)
        if x is not None:
            return x
        m = VARREF.search(v)
        if m:
            lows = []
            for n in self.expand(m.group(1), owner):
                if n in self.floors:
                    lows.append(self.floors[n])
                elif n in self.changed or n not in self.values:
                    return None
                else:
                    if n not in self.lows:
                        self.lows[n] = None  # 自己引用自己时，说不准
                        got = [self.low(x, o) for x, o in self.values[n]]
                        self.lows[n] = None if None in got else min(got)
                    lows.append(self.lows[n])
            return None if not lows or None in lows else min(lows)
        hit = self.defs["value"].get(v)
        if not hit:
            return None
        if ("值", v) not in self.lows:
            self.lows["值", v] = None
            self.lows["值", v] = self.low(hit[2].val, v)
        return self.lows["值", v]

    def costs(self, text: str, strict=True) -> list[str]:
        """凡改必有代价：逐项对代价表。没登记、标着合格却没写代价的算错；标“待补”的只列待办。strict=False 时全列待办。"""
        rows, out, by = {}, [], defaultdict(list)

        def fault(n, f, line, what):
            if strict:
                self.say("错", f, line, f"{n} {what}")
            else:
                by[what].append(n)

        for s in text.split("\n"):
            cells = [c.strip() for c in s.strip().strip("|").split("|")] if s.lstrip().startswith("| `") else []
            if cells:
                n = cells[0].strip("`")
                if n in rows:
                    out.append(f"代价表：{n} 登记了两回")
                rows[n] = cells
        items = {}  # 登记名 → （文件，行，挂着的说明键；按钮的说明在界面里，这里不查挂没挂）
        for n, (f, line, _) in self.defs["effect"].items():
            if re.match(r"hb_(act|do)_", n):
                items[n] = (f, line, None)
        for f, tree in self.trees.items():
            if not f.startswith("events/") or f.endswith("debug.txt"):
                continue
            for o in (o for ev in tree for o in ev.kids if o.key == "option"):
                tips = [k.val if isinstance(k.val, str) else k.get("text") for k in o.kids if k.key == "custom_tooltip"]
                n = o.get("name")
                items[n if isinstance(n, str) else f"{f}:{o.line}"] = (f, o.line, tips)
        for n, (f, line, tips) in items.items():
            c = rows.get(n)
            if not c:
                fault(n, f, line, "没有登记代价（design/代价表.md，见规格第 13 节）")
                continue
            if len(c) != 8 or not all(c):
                fault(n, f, line, f"在代价表里要写满八格，现有 {sum(map(bool, c))} 格")
                continue
            if c[7].startswith("待补"):
                by["代价待补，" + c[7][2:].lstrip("：") + "："].append(n)
                continue
            if c[7] != "合格":
                fault(n, f, line, "在代价表里的状态只能是“合格”或“待补：缘由”")
            key = c[6].strip("`")
            if key not in self.loc:
                fault(n, f, line, f"的说明 {key} 没有这条文字")
            elif LABEL.search(self.loc[key][2]):
                fault(n, self.loc[key][0], self.loc[key][1], f"的说明 {key} 还挂着“代价：”或“中饱”，运行 tools/hubu_text.py")
            elif tips is not None and key not in tips:
                fault(n, f, line, f"没有挂上说明 {key}，玩家看不见代价")
        self.costed = set(rows) - set(items)
        return out + [f"{k} {len(v)} 项：{' '.join(v)}" for k, v in by.items()]

    def against_spec(self) -> list[str]:
        sp, out = spec(), []
        by = defaultdict(list)
        for n, (_, who, _) in sp["vars"].items():
            hit = any(w.startswith(n[:-1]) for w in self.written) if n.endswith("*") else \
                any(w == n or "*" in w and re.fullmatch(re.escape(w).replace(r"\*", r"\w*"), n) for w in self.written)
            if not hit:
                by[who, "变量没人写"].append(n)
        for n, (kind, who) in sp["calls"].items():
            hit = self.defs[kind].get(n)
            if not hit:
                by[who, f"{KIND_CN[kind]}没有"].append(n)
            elif not hit[2].kids and n != "hb_init":
                by[who, f"{KIND_CN[kind]}还是空壳"].append(n)
        shown = {n for k, n, f, *_ in self.refs if k == "sgui"}
        if any(f.startswith("gui/") for f in self.trees):
            sg = " ".join(str(x) for f in self.trees if "scripted_guis" in f for x in [Path(self.mod / f).read_text(encoding="utf-8-sig")])
            for n in sp["calls"]:
                if n.startswith("hb_act_") and n not in sg:
                    by["界面", "按钮没接上"].append(n)
        for n in self.defs["sgui"]:
            if n not in shown:
                by["界面", "scripted_gui 没有控件引用"].append(n)
        for (who, what), names in by.items():
            out.append(f"{who}：{what} {len(names)} 个：{' '.join(names)}")
        return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--mod", default="hubu")
    a.add_argument("--with", dest="base", nargs="*", default=[], help="与哪些 mod 同时加载；其中的定义都算数，但不报它们的错")
    a.add_argument("--only", nargs="*", default=[])
    a.add_argument("--no-hint", action="store_true")
    a.add_argument("--no-spec", action="store_true")
    o = a.parse_args()
    mod = Path(o.mod) if os.path.isabs(o.mod) else ROOT / "mod" / o.mod
    if not mod.is_dir():
        sys.exit(f"没有 {mod}")
    lint = Lint(mod)
    lint.load()
    lint.scan()
    debts = []
    if not o.no_spec:
        tables = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "design").glob(COSTS))}
        debts = lint.costs("\n".join(tables.values()), strict=mod.name == "hubu")
        gone = sorted(n for n in lint.costed if mod.name == "hubu" and f"| `{n}` |" in tables.get("代价表.md", ""))
        debts += [f"代价表里有、脚本里没有 {len(gone)} 项：{' '.join(gone)}"] if gone else []
    mine = set(lint.out) | set(lint.trees) | {v[0] for v in lint.loc.values()}
    for b in o.base:
        lint.borrow(ROOT / "mod" / b)
    lint.judge()
    for f in set(lint.out) - mine:
        del lint.out[f]
    count = defaultdict(int)
    for f in sorted(lint.out):
        if o.only and not any(x in f for x in o.only):
            continue
        rows = sorted((r for r in lint.out[f] if not (o.no_hint and r[0] == "提示")), key=lambda r: (r[0] != "错", r[1]))
        if rows:
            print(f"\n{f}")
        for level, ln, text in rows:
            count[level] += 1
            print(f"  {level} {f'第 {ln} 行 ' if ln else ''}{text}")
    todo = lint.against_spec() if not o.no_spec and mod.name == "hubu" else []
    todo += debts
    if todo:
        print("\n待办（规格要求，尚未实现）")
        for t in todo:
            print("  " + t)
    print(f"\n{len(lint.trees)} 个脚本、{len(lint.loc)} 条文字：{count['错']} 错，{count['提示']} 提示，{len(todo)} 类待办")
    sys.exit(1 if count["错"] else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
