"""按启用的 mod 生成“认公司总部”的名单。总部建筑由引擎按公司名生成，脚本里无法通配，只能逐个写名。

用法：python -X utf8 tools/hubu_companies.py [--out 文件] [--list content_load.json]
仓库里的 hb_companies.txt 是空名单；装进游戏时用 --out 写到装好的那一份。换了 mod 组合要重跑。
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

USER = Path.home() / "Documents/Paradox Interactive/Victoria 3"
GAME = Path("D:/steam/steamapps/common/Victoria 3/game")
KEY = re.compile(r"^(?:[A-Z_]+:)?company_(\w+)\s*=\s*\{", re.M)


def names(root: Path) -> set[str]:
    out: set[str] = set()
    for f in sorted((root / "common/company_types").glob("*.txt")):
        out |= set(KEY.findall(f.read_text(encoding="utf-8-sig", errors="replace")))
    return out


def render(found: list[str]) -> str:
    body = "".join(f"\thb_mk_find = {{ T = {n} }}\n" for n in found) or "\thb_mk_find = { T = construction_power_bloc }\n"
    return "\ufeff# 别的 mod 带来的公司。由 tools/hubu_companies.py 生成，勿手改\nhb_mk_find_local = {\n" + body + "}\n"


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path)
    a.add_argument("--list", type=Path, default=USER / "content_load.json")
    a = a.parse_args()
    mods = [Path(m["path"]) for m in json.loads(a.list.read_text(encoding="utf-8"))["enabledMods"]]
    found = sorted(set().union(*[names(m) for m in mods], set()) - names(GAME))
    print(f"{len(mods)} 个 mod，{len(found)} 家公司")
    if a.out:
        a.out.write_text(render(found), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
