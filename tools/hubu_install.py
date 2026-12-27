"""把 mod/hubu 与 mod/hubu_difang 合成一个“户部”，装进自己的游戏。启动器里只须启用“户部”一项。

用法：python -X utf8 tools/hubu_install.py [--to 目录]   默认 文档/Paradox Interactive/Victoria 3/mod/vic3_hubu
旧的一份先挪到 data/旧版户部/<时间>。游戏开着时不装。换了 mod 组合或游戏更新后重跑（先重跑 hubu_state_tab、hubu_tax_gen、hubu_yamen_gen、hubu_build_gen）。
"""
import argparse
import filecmp
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hubu_companies  # noqa: E402
from vic3_test import playing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PARTS = [ROOT / "mod/hubu_difang", ROOT / "mod/hubu"]  # 简介以“户部”的为准
NEED = [f"gui/{x}_panel.gui" for x in ("states", "budget", "building_details", "construction", "map_list")]


def merge(to: Path) -> None:
    """两份合一。除简介外不许有同名文件，免得一份盖掉另一份。"""
    seen: set = set()
    for part in PARTS:
        for f in (f for f in part.rglob("*") if f.is_file()):
            rel = f.relative_to(part)
            if rel in seen and rel.name != "metadata.json":
                sys.exit(f"两边都有 {rel}，不装")
            seen.add(rel)
            (to / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, to / rel)
    if gone := [n for n in NEED if not (to / n).exists()]:
        sys.exit(f"缺 {gone}，先跑 hubu_state_tab、hubu_tax_gen、hubu_yamen_gen、hubu_build_gen")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--to", type=Path, default=hubu_companies.USER / "mod/vic3_hubu")
    to = a.parse_args().to
    if playing():
        sys.exit("游戏正开着，关了再装")
    new = ROOT / "data/户部待装"
    shutil.rmtree(new, ignore_errors=True)
    merge(new)
    sys.argv = [sys.argv[0], "--out", str(new / "common/scripted_effects/hb_companies.txt")]
    hubu_companies.main()
    if to.exists():
        old = ROOT / "data/旧版户部" / time.strftime("%Y%m%d-%H%M%S")
        shutil.copytree(to, old)
        shutil.rmtree(to)
        print("旧版存在", old)
    shutil.copytree(new, to)
    files = [f.relative_to(new) for f in new.rglob("*") if f.is_file()]
    _, bad, err = filecmp.cmpfiles(new, to, [str(f) for f in files], shallow=False)
    print(f"装好 {len(files)} 个文件，核对{'无误' if not bad and not err else '有误：' + str(bad + err)}")
    shutil.rmtree(new)


if __name__ == "__main__":
    main()
