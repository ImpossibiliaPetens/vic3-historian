"""把测试日志里的 `HB|日期|国家|名=值|…` 整理成 CSV 和一张曲线图，并报出危机、极值、越界。

用法：python -X utf8 tools/hubu_log.py [--logs E:/vic3-test/logs] [--tag 国家] [--vars rate heat …] [--out 目录/名字]
默认输出 E:/vic3-test/hubu.csv 与 hubu.png；变量名带不带 hb_ 都可以。红底为恐慌，浅底为清算、萧条。
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hubu_lint import spec  # noqa: E402

PHASE = {1: "宽松", 2: "繁荣", 3: "狂热", 4: "恐慌", 5: "清算", 6: "萧条"}
PAPER, INK, RED, DIM, EDGE = "#f4ead3", "#2a2219", "#b23527", "#85745a", "#c9b48a"


def number(s: str) -> float:
    s = s.strip().replace(",", "").replace("−", "-").rstrip("%")
    s = re.sub(r"#\w+ |#!", "", s)
    try:
        return float(s)
    except ValueError:
        return math.nan


def day(text: str) -> tuple | None:
    """游戏中文界面写作“3月 25, 1836”，也认 1836.3.25、1836年3月25日。"""
    d = [int(x) for x in re.findall(r"\d+", text)]
    if len(d) != 3:
        return None
    y, m, n = (d[2], d[0], d[1]) if d[2] > 999 else d
    return (y, m, n) if y > 999 and 1 <= m <= 12 and 1 <= n <= 31 else None


def read(folder: Path):
    """返回 {国家: {日期: {名: 值}}}、读不成数的记录、文件名。"""
    files = [folder / "hb.log"] if (folder / "hb.log").exists() else sorted(folder.glob("debug*.log"), key=lambda p: p.stat().st_mtime)
    data, odd = defaultdict(dict), Counter()
    for p in files:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                i = line.find("HB|")
                if i < 0:
                    continue
                part = line[i:].strip().split("|")
                if len(part) < 4:
                    odd["字段不全"] += 1
                    continue
                d = day(part[1])
                if not d:
                    odd[f"日期读不懂：{part[1][:20]}"] += 1
                    continue
                row = data[part[2].strip()].setdefault(d, {})
                for x in part[3:]:
                    k, eq, v = x.partition("=")
                    if eq:
                        row[re.sub(r"^hb_", "", k.strip())] = number(v)
    return data, odd, files


def year(d) -> float:
    return d[0] + (d[1] - 1) / 12 + (d[2] - 1) / 365


def crises(rows: dict) -> list[tuple]:
    """每次进入恐慌（阶段 4）：(起, 止, 之前的炒作贷款, 之前的信用)。"""
    out, last = [], None
    for d in sorted(rows):
        ph = rows[d].get("phase")
        if ph is None or math.isnan(ph):
            continue
        ph = round(ph)
        if ph == 4 and last != 4:
            out.append([d, d, rows[d].get("spec"), rows[d].get("credit")])
        elif ph == 4:
            out[-1][1] = d
        last = ph
    return out


def report(tag, rows, limits):
    ds = sorted(rows)
    names = list(dict.fromkeys(k for d in ds for k in rows[d]))
    print(f"\n【{tag or '无名'}】{'.'.join(map(str, ds[0]))} 至 {'.'.join(map(str, ds[-1]))}，{len(ds)} 个月")
    gaps = [(a, b) for a, b in zip(ds, ds[1:]) if year(b) - year(a) > .13]
    if gaps:
        print(f"  日志断了 {len(gaps)} 处，头一处 {gaps[0][0]} 至 {gaps[0][1]}")
    c = crises(rows)
    if any("phase" in r for r in rows.values()):
        print(f"  恐慌 {len(c)} 次" + (f"，间隔（年）：{'、'.join(f'{year(b[0]) - year(a[0]):.1f}' for a, b in zip(c, c[1:]))}" if len(c) > 1 else ""))
        for a, b, sp, cr in c:
            print(f"    {a[0]}.{a[1]} 起，{round((year(b) - year(a)) * 12) + 1} 个月" + (f"，当时 spec {sp:.1f}" if sp is not None else "") + (f"，credit {cr:.1f}" if cr is not None else ""))
        stay = Counter(round(r["phase"]) for r in rows.values() if "phase" in r and not math.isnan(r["phase"]))
        print("  各阶段月数：" + "，".join(f"{PHASE.get(k, k)} {v}" for k, v in sorted(stay.items())))
    print(f"  {'变量':<10}{'最小':>11}{'最大':>11}{'平均':>11}{'末值':>11}  备注")
    for n in names:
        seq = [(d, rows[d][n]) for d in ds if n in rows[d]]
        ok = [(d, v) for d, v in seq if math.isfinite(v)]
        note = []
        if len(ok) < len(seq):
            bad = next(d for d, v in seq if not math.isfinite(v))
            note.append(f"!! 不是数 {len(seq) - len(ok)} 次，头一次 {bad[0]}.{bad[1]}")
        if not ok:
            print(f"  {n:<10}{'—':>11}{'—':>11}{'—':>11}{'—':>11}  {'；'.join(note)}")
            continue
        vs = [v for _, v in ok]
        lo, hi = limits.get(n) or (None, None)
        if lo is not None:
            eps = (hi - lo) * 1e-3 + .006
            out = [(d, v) for d, v in ok if v < lo - eps or v > hi + eps]
            if out:
                note.append(f"!! 越界 {len(out)} 次（应在 {lo:g}–{hi:g}），头一次 {out[0][0][0]}.{out[0][0][1]} = {out[0][1]:g}")
            for edge, lab in ((lo, "下限"), (hi, "上限")):
                k = sum(abs(v - edge) <= eps for v in vs)
                if k > len(vs) * .2 and len(vs) > 12 and max(vs) - min(vs) > eps:
                    note.append(f"{k / len(vs):.0%} 的时候顶在{lab}")
        if len(vs) > 12 and max(vs) - min(vs) < 1e-9:
            note.append("全程没动过")
        print(f"  {n:<10}{min(vs):>11,.2f}{max(vs):>11,.2f}{sum(vs) / len(vs):>11,.2f}{vs[-1]:>11,.2f}  {'；'.join(note)}")


def draw(path: Path, tag, rows, names, limits):
    from PIL import Image, ImageDraw, ImageFont
    font = lambda n: next((ImageFont.truetype(f, n) for f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc") if Path(f).exists()), ImageFont.load_default())  # noqa: E731
    big, small = font(18), font(13)
    ds = sorted(rows)
    x0, x1 = year(ds[0]), max(year(ds[-1]), year(ds[0]) + .1)
    cols, W, H = 3, 520, 170
    lines = math.ceil(len(names) / cols)
    im = Image.new("RGB", (cols * W + 20, lines * H + 50), PAPER)
    dr = ImageDraw.Draw(im)
    dr.text((14, 12), f"户部 · {tag}  {ds[0][0]}.{ds[0][1]} – {ds[-1][0]}.{ds[-1][1]}   红底：恐慌；灰底：清算、萧条", font=big, fill=INK)
    for i, n in enumerate(names):
        L, T = 10 + i % cols * W + 62, 50 + i // cols * H + 26
        R, B = L + W - 84, T + H - 52
        X = lambda d: L + (year(d) - x0) / (x1 - x0) * (R - L)  # noqa: E731
        for a, b in zip(ds, ds[1:] + ds[-1:]):
            ph = rows[a].get("phase", 0)
            ph = 0 if math.isnan(ph) else round(ph)
            if ph >= 4:
                dr.rectangle((X(a), T, max(X(a) + 1, X(b)), B), fill="#e9b9a8" if ph == 4 else "#e6d8b8")
        seq = [(d, rows[d].get(n, math.nan)) for d in ds]
        ok = [v for _, v in seq if math.isfinite(v)]
        dr.text((L, T - 21), n, font=big if len(n) < 9 else small, fill=INK)
        if ok:
            lo, hi = min(ok), max(ok)
            dr.text((R, T - 17), f"末 {ok[-1]:,.2f}", font=small, fill=RED, anchor="ra")
            if hi - lo < 1e-9:
                lo, hi = lo - 1, hi + 1
            Y = lambda v: B - (v - lo) / (hi - lo) * (B - T)  # noqa: E731
            for v in (lo, hi):
                dr.line((L, Y(v), R, Y(v)), fill=EDGE)
                dr.text((L - 6, Y(v)), f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.4g}", font=small, fill=DIM, anchor="rm")
            run = []
            for d, v in seq + [(ds[-1], math.nan)]:
                if math.isfinite(v):
                    run.append((X(d), Y(v)))
                    continue
                if len(run) > 1:
                    dr.line(run, fill=INK, width=2)
                elif run:
                    dr.ellipse((run[0][0] - 2, run[0][1] - 2, run[0][0] + 2, run[0][1] + 2), fill=INK)
                run = []
        step = next((s for s in (1, 2, 5, 10, 20, 50) if (x1 - x0) / s <= 7), 50)
        for y in range(math.ceil(x0 / step) * step, int(x1) + 1, step):
            dr.text((X((y, 1, 1)), B + 3), str(y), font=small, fill=DIM, anchor="ma")
    im.save(path)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--logs", default="E:/vic3-test/logs")
    a.add_argument("--tag", help="画哪一国，默认记录最多的")
    a.add_argument("--vars", nargs="*", help="只画这些变量，默认全部（h_ 序列除外）")
    a.add_argument("--out", default="E:/vic3-test/hubu", help="输出文件名，不带扩展名")
    o = a.parse_args()
    data, odd, files = read(Path(o.logs))
    for k, n in odd.items():
        print(f"跳过 {n} 行：{k}")
    if not data:
        sys.exit(f"{len(files)} 个日志里没有可用的 HB| 行。hb_debug 开了吗？")
    limits = {k[3:]: v[0] for k, v in spec()["vars"].items() if v[0]}
    names = list(dict.fromkeys(k for rows in data.values() for r in rows.values() for k in r))
    out = Path(o.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["日期", "国家", *names])
        for tag, rows in data.items():
            for d in sorted(rows):
                w.writerow([".".join(map(str, d)), tag, *(rows[d].get(n, "") for n in names)])
    order = sorted(data, key=lambda t: -len(data[t]))
    if o.tag and o.tag not in data:
        sys.exit(f"没有 {o.tag}，只有：{'、'.join(order)}")
    for t in [o.tag] if o.tag else order:
        report(t, data[t], limits)
    tag = o.tag or order[0]
    have = {k for r in data[tag].values() for k in r}
    want = [v.removeprefix("hb_") for v in o.vars] if o.vars else [n for n in names if n in have and not n.startswith("h_")]
    draw(out.with_suffix(".png"), tag, data[tag], [n for n in want if n in have], limits)
    print(f"\n{out.with_suffix('.csv')}\n{out.with_suffix('.png')}（{tag}）")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
