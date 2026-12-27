"""户部各模组的文字统一口径：后果直接写，不挂“代价”二字；私吞的一律叫“贪墨”。

生成器写文件前过一遍 tidy；手写的文字文件改过后也可运行：python -X utf8 tools/hubu_text.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WHO = ("领工钱和存钱的人", "眼下的国库")  # 说的是谁吃亏，不是出什么事
LINE = re.compile(r'^(\s*[\w.\-]+:\d* ")(.*)("\s*)$')


def one(s: str) -> str:
    s = s.replace("胥吏中饱", "胥吏贪墨").replace("中饱", "贪墨").replace("代价落在：", "吃亏的：").replace("代价同加息", "后果同加息").replace("；代价一两年后", "；坏处一两年后")
    s = re.sub(r"#b 代价：#!吃亏的是", "#b 吃亏：#!", s)
    s = re.sub(r"#b 代价：#!(?=" + "|".join(WHO) + ")", "#b 吃亏：#!", s)
    return re.sub(r"(?:#b )?代价：(?:#!)?", "", s)


def tidy(text: str) -> str:
    """只动文字文件里引号内的话。"""
    return "\n".join(m[1] + one(m[2]) + m[3] if (m := LINE.match(x)) else x for x in text.split("\n"))


if __name__ == "__main__":
    for f in sorted((ROOT / "mod").glob("hubu*/localization/**/*.yml")):
        a = f.read_text(encoding="utf-8-sig")
        if (b := tidy(a)) != a:
            f.write_text(b, encoding="utf-8-sig", newline="\n")
            print(f.relative_to(ROOT))
