"""从游戏本体和已启用的模组里读取中文名称、法律分组，并缓存。"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import paths

_LINE = re.compile(r'^\s*([\w\-]+):\d*\s*"(.*)"', re.M)
_REF = re.compile(r"\$([\w\-]+)(?:\|[^$]*)?\$")

# 存档里有、但本地化里查不到或译名不适合直接用的
_FALLBACK = {
    "puppet": "傀儡国", "protectorate": "保护国", "dominion": "自治领", "tributary": "朝贡国",
    "vassal": "附庸", "colony": "殖民地", "personal_union": "共主邦联", "chartered_company": "特许公司",
    "crown_land": "王室领地", "rivalry": "宿敌", "embargo": "禁运", "damage_relations": "破坏关系",
    "improve_relations": "改善关系", "support_separatism": "支持分离主义", "decrease_payments": "减免上缴",
    "increase_payments": "增加上缴", "exempt_from_service": "免除军役", "money_transfer": "资金援助",
    "trade_privilege": "贸易特权", "toll_exemption": "免除通行费", "defensive_pact": "防御同盟",
    "alliance": "同盟", "military_access": "军事通行权", "investment_rights": "投资权",
    "movement_royalist_constitutional": "立宪保皇运动", "movement_royalist_absolutist": "专制保皇运动",
    "customs_union": "关税同盟", "very_low": "极低", "low": "低", "medium": "中", "high": "高",
    "very_high": "极高",
}


class GameData:
    def __init__(self, names: dict[str, str], law_groups: dict[str, str], sectors: dict[str, str] | None = None,
                 goods: list | None = None, progress: dict[str, int] | None = None, stances: dict | None = None):
        self.names = names
        self.law_groups = law_groups
        self.progress = progress or {}  # 法律 → 游戏标定的进步度
        self.stances = stances or {}  # 主张 → {法律: 好恶，-2 至 2}
        self.goods = goods or []  # [内部名, 基准价]，次序即存档里的商品编号
        self.sectors = sectors or {}  # 建筑 → 农 / 采 / 工 / 城 / 公

    def name(self, key, default: str | None = None) -> str:
        if key is None:
            return default or "不详"
        key = str(key)
        if key.startswith("building_company_"):
            return self.name(key[9:], default) + "总部"
        m = re.fullmatch(r"principle_(\w+)_(\d)", key)
        if m:
            return f"{self.name('principle_group_' + m.group(1), m.group(1))}（{m.group(2)}级）"
        return self.names.get(key) or _FALLBACK.get(key) or default or key

    def has(self, key: str) -> bool:
        return key in self.names or key in _FALLBACK

    def law_group(self, law: str) -> str:
        return self.law_groups.get(law, "其他")

    @classmethod
    def load(cls) -> "GameData":
        game = paths.game_dir()
        roots = ([game / "game"] if game else []) + paths.enabled_mods()
        h = hashlib.sha1()
        for r in roots:
            h.update(str(r).encode())
            for f in _loc_files(r):
                st = f.stat()
                h.update(f"{f.name}{st.st_size}{st.st_mtime_ns}".encode())
        stamp = h.hexdigest()
        cache = paths.DATA_DIR / "gamedata.json"
        if cache.exists():
            try:
                c = json.loads(cache.read_text(encoding="utf-8"))
                if c["stamp"] == stamp:
                    return cls(c["names"], c["law_groups"], c["sectors"], c["goods"], c["progress"], c["stances"])
            except (ValueError, KeyError):
                pass
        names, groups, sectors = _build(roots)
        goods = _goods(roots)
        progress, stances = _opinions(roots)
        if roots:
            paths.write_json(cache, {"stamp": stamp, "names": names, "law_groups": groups, "sectors": sectors, "goods": goods,
                                     "progress": progress, "stances": stances}, compact=True)
        return cls(names, groups, sectors, goods, progress, stances)


def _loc_files(root: Path) -> list[Path]:
    loc = root / "localization"
    files = sorted(loc.rglob("*_l_simp_chinese.yml")) if loc.exists() else []
    # replace 目录的优先级最高，放到最后覆盖
    return sorted(files, key=lambda f: "replace" in (p.lower() for p in f.parts))


def _build(roots: list[Path]):
    raw: dict[str, str] = {}
    late: dict[str, str] = {}
    for r in roots:
        for f in _loc_files(r):
            found = dict(_LINE.findall(f.read_text(encoding="utf-8-sig", errors="replace")))
            (late if any(p.lower() == "replace" for p in f.parts) else raw).update(found)
    raw.update(late)

    def resolve(v: str, depth=0) -> str:
        if depth < 4:
            v = _REF.sub(lambda m: resolve(raw.get(m.group(1), ""), depth + 1), v)
        return v

    names = {}
    for k, v in raw.items():
        if len(v) > 120 or k.endswith(("_desc", "_tooltip", "_TOOLTIP", "_DESC")):
            continue
        v = resolve(v)
        v = re.sub(r"#[A-Za-z_;:]+\s|#!|@\w+!", "", v)
        if "[" in v or "\\n" in v or not v.strip() or len(v) > 40:
            continue
        names[k] = v.strip()

    groups = {}
    for r in roots:
        for f in sorted((r / "common" / "laws").glob("*.txt")):
            t = re.sub(r"#.*", "", f.read_text(encoding="utf-8-sig", errors="replace"))
            for m in re.finditer(r"^(?:\w+:)?(law_\w+)\s*=\s*\{(.*?)^\}", t, re.S | re.M):
                g = re.search(r"\bgroup\s*=\s*(\w+)", m.group(2))
                if g:
                    groups[m.group(1)] = g.group(1)
    return names, groups, _sectors(roots)


def _blocks(text: str):
    """顶层的 名字 = { … } 块。"""
    return re.findall(r"^(?:\w+:)?(\w+)\s*=\s*\{(.*?)^\}", re.sub(r"#.*", "", text), re.S | re.M)


def _opinions(roots: list[Path]):
    """每条法律的进步度，以及各种主张对法律的好恶。"""
    level = {"strongly_disapprove": -2, "disapprove": -1, "neutral": 0, "approve": 1, "strongly_approve": 2}
    progress, stances = {}, {}
    for r in roots:
        for f in sorted((r / "common" / "laws").glob("*.txt")):
            for name, body in _blocks(f.read_text(encoding="utf-8-sig", errors="replace")):
                m = re.search(r"\bprogressiveness\s*=\s*(-?\d+)", body)
                if m:
                    progress[name] = int(m.group(1))
        for f in sorted((r / "common" / "ideologies").glob("*.txt")):
            for name, body in _blocks(f.read_text(encoding="utf-8-sig", errors="replace")):
                found = re.findall(r"\b(law_\w+)\s*=\s*(" + "|".join(level) + r")\b", body)
                if found:
                    stances[name] = {k: level[v] for k, v in found}
    return progress, stances


def _goods(roots: list[Path]) -> list:
    files = {}
    for r in roots:  # 模组的同名文件整个取代原文件
        for f in (r / "common" / "goods").glob("*.txt"):
            files[f.name] = f
    out: dict[str, float] = {}
    for _, f in sorted(files.items()):
        for name, body in _blocks(f.read_text(encoding="utf-8-sig", errors="replace")):
            m = re.search(r"\bcost\s*=\s*([\d.]+)", body)
            if m:
                out[name] = float(m.group(1))
    return [[k, v] for k, v in out.items()]


def _sectors(roots: list[Path]) -> dict[str, str]:
    parent, bgroup = {}, {}
    for r in roots:
        for f in sorted((r / "common" / "building_groups").glob("*.txt")):
            for name, body in _blocks(f.read_text(encoding="utf-8-sig", errors="replace")):
                m = re.search(r"\bparent_group\s*=\s*(\w+)", body)
                parent[name] = m.group(1) if m else None
        for f in sorted((r / "common" / "buildings").glob("*.txt")):
            for name, body in _blocks(f.read_text(encoding="utf-8-sig", errors="replace")):
                m = re.search(r"\bbuilding_group\s*=\s*(\w+)", body)
                if m:
                    bgroup[name] = m.group(1)

    def sector(g):
        chain = []
        while g and g not in chain:
            chain.append(g)
            g = parent.get(g)
        c = set(chain)
        if c & {"bg_manufacturing", "bg_power", "bg_construction"}:
            return "工"
        if c & {"bg_mining", "bg_oil_extraction", "bg_gold_fields"}:
            return "采"
        if c & {"bg_agriculture", "bg_ranching", "bg_plantations", "bg_extraction"}:
            return "农"
        if c & {"bg_government", "bg_military", "bg_infrastructure"}:
            return "公"
        return "城"
    return {b: sector(g) for b, g in bgroup.items()}
