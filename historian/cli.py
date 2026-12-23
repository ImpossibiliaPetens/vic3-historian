"""命令行入口：python -m historian [run|setup|analyze|report|doctor|mcp]"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        if s:
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="historian", description="维多利亚3 史官")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run", help="打开悬浮窗（默认）")
    p.add_argument("--with-game", action="store_true", help="游戏关闭后自动退出")
    p = sub.add_parser("autostart", help="随游戏启动：on / off / status")
    p.add_argument("state", choices=["on", "off", "status"], nargs="?", default="status")
    p = sub.add_parser("autosave", help="自动存档频率，即史官更新的频率")
    p.add_argument("every", choices=["monthly", "quarteryear", "halfyear", "yearly"])
    sub.add_parser("guard")  # 内部使用：守候游戏启动
    sub.add_parser("setup", help="设置游戏的存档格式")
    sub.add_parser("doctor", help="检查各项环境是否就绪")
    p = sub.add_parser("learn", help="由同一局面的二进制与文本存档生成字段对照表")
    p.add_argument("binary", type=Path)
    p.add_argument("text", type=Path)
    sub.add_parser("report", help="导出当前这局的史书")
    sub.add_parser("mcp", help="启动 MCP 服务")
    p = sub.add_parser("analyze", help="分析存档并记入史册；可按时间顺序给多份")
    p.add_argument("saves", nargs="+", type=Path)
    p = sub.add_parser("snap")  # 内部使用：监视器调用的解析进程
    p.add_argument("save", type=Path)
    p.add_argument("out", type=Path)
    a = ap.parse_args()
    return globals()["c_" + (a.cmd or "run")](a)


def c_run(a):
    from .overlay import main as run
    return run(getattr(a, "with_game", False))


def c_guard(a):
    from .autostart import guard
    return guard()


def c_learn(a):
    from . import melt
    print(melt.learn(a.binary, a.text))
    return 0


def c_autosave(a):
    from . import setup_game
    print(f"自动存档改为{setup_game.AUTOSAVE[a.every]}：" + setup_game.autosave(a.every))
    return 0


def c_autostart(a):
    from . import autostart
    if a.state == "on":
        autostart.enable()
    elif a.state == "off":
        autostart.disable()
    print("随游戏启动：" + ("开" if autostart.enabled() else "关"))
    return 0


def c_snap(a):
    from .gamedata import GameData
    from .savefile import BinarySaveError, SaveError, SaveFile
    from .snapshot import build
    try:
        r = {"ok": True, "snapshot": build(SaveFile(a.save), GameData.load())}
    except BinarySaveError as e:
        r = {"ok": False, "binary": True, "error": f"《{a.save.stem}》读不了：{e}"}
    except SaveError as e:
        r = {"ok": False, "error": f"《{a.save.stem}》读取失败：{e}"}
    except Exception as e:
        r = {"ok": False, "error": f"《{a.save.stem}》读取失败：{type(e).__name__}: {e}"}
    a.out.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return 0


def c_setup(a):
    from . import setup_game
    print(setup_game.enable())
    print()
    return c_doctor(a)


def c_analyze(a):
    from . import digest, store
    from .gamedata import GameData
    from .savefile import SaveError, SaveFile
    from .snapshot import build
    gd, g = GameData.load(), None
    for f in a.saves:
        try:
            s = build(SaveFile(f), gd)
        except (SaveError, OSError) as e:
            print(f"{f.name}：{e}")
            continue
        g = store.Game(s["playthrough"])
        r = g.ingest(s, gd)
        print(f"{f.name}：{s['player']['name']} {s['date']}，{r['status']}，新录 {len(r['events'])} 事")
    if not g:
        return 1
    print("\n" + digest.state(g, gd) + "\n\n" + digest.leviathan(g))
    return 0


def c_report(a):
    from . import report, store
    from .gamedata import GameData
    g = store.current()
    if not g:
        print("史册尚空。")
        return 1
    print(report.write(g, GameData.load()))
    return 0


def c_doctor(a):
    from . import paths, setup_game
    from .brain import clean_env, find_claude
    bad = 0

    def row(ok, text):
        nonlocal bad
        bad += not ok
        print(("[好] " if ok else "[缺] ") + text)
    g = paths.game_dir()
    row(bool(g), f"游戏目录：{g or '未找到，请在 config/settings.json 填写 game_dir'}")
    d = paths.save_dir()
    row(d.exists(), f"存档目录：{d}")
    row(setup_game.current() == setup_game.WANT, "存档格式：" + ("已设为文本压缩" if setup_game.current() == setup_game.WANT else "未设置，请运行 首次设置.bat"))
    from . import melt
    print(f"[{'好' if melt.available() else '　'}] 二进制存档：{'可直接读' if melt.available() else '缺少对照表，只能读文本存档'}")
    auto = setup_game.current("autosave") or "monthly"  # 每月是游戏默认值，游戏不写进文件
    print(f"[　] 自动存档：{setup_game.AUTOSAVE.get(auto, auto)}（史官随存档更新）")
    exe = find_claude()
    row(bool(exe), f"Claude Code：{exe or '未安装'}")
    if exe:
        try:
            r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=clean_env(), timeout=30)
            i = json.loads(r.stdout)
            row(bool(i.get("loggedIn")), f"登录状态：{'已登录，' + str(i.get('subscriptionType')) + ' 订阅' if i.get('loggedIn') else '未登录，请在终端运行 claude'}")
        except (ValueError, OSError, subprocess.TimeoutExpired):
            row(False, "登录状态：无法确认")
    print("\n" + ("万事俱备，双击“启动史官.bat”即可。" if not bad else f"有 {bad} 项需要处理。"))
    return 1 if bad else 0


def c_mcp(a):
    from .mcp_server import serve
    serve()
    return 0
