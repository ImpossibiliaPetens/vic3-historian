"""手令：秘书能下的全部指令，以及它们的编码、校验、传递与台账。

这张表是唯一的底本：模型只能从中选，程序照它校验，户部模组里的 hb_sec 各文件也由 tools/hubu_sec_gen.py 据此译出。
传递有两条路，户部那边办法相同：
- 点选（默认）：户部的“手令”小窗列着表里每一道，秘书指明在哪一页、哪一行，玩家自己点。
- 直接传令（玩家试通后才开）：向游戏窗口投一串按键，合成一个十二位数：指令两位、参数两位、序号六位、校验两位。
  序号只增，旧号一律不认，所以同一道可以放心重发。
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from . import paths, winapi

SALT = 41


@dataclass(frozen=True)
class Order:
    name: str
    code: int
    text: str           # 奏折里怎么说；{n} 为参数
    hint: str           # 给模型看的用途与代价
    lo: int = 0         # 参数范围；lo = hi = 0 表示不带参数
    hi: int = 0
    big: bool = False   # 大事，须玩家点“准”
    kind: str = "act"   # act 办一次；goal 逐月续办，每月一档；switch 委派；policy 方针；crisis 还不起钱时才有的路
    can: str = ""
    act: str = ""
    why: tuple = ()     # 不准时的缘由，依次查
    hidden: bool = False  # 只供程序自用，不给模型看，模型给了也不认
    part: str = ""      # 只有存档里见到这个户部变量（去掉 hb_），才拿给模型选：所属的那一部分可能还没装


SWITCH = {0: "收归亲理", 1: "委派属官"}
POLICY = {"pol_money": ("稳物价", "保增长", "防泡沫"), "pol_debt": ("少借", "量入为出", "放手借"), "pol_gran": ("平粮价", "多备荒"), "pm_aid_pol": ("不派", "量力", "多派"), "p_way": ("听督抚", "官办", "官督商办", "商办"), "p_cap": ("从紧", "照旧", "从宽"), "pol_prov": ("收权", "放权", "看省下菜")}

_A = [
    Order("rate_up", 1, "官定利率上调{n}厘", "加息 n 厘（一厘就是一个百分点，“三厘”即 n=3），每月动一个点。压通胀、压炒作、留住热钱，但工厂借钱也变贵，半年到一年后见效", 1, 5, kind="goal", can="hb_can_rate_up", act="hb_act_rate_up"),
    Order("rate_down", 2, "官定利率下调{n}厘", "减息 n 厘（一厘就是一个百分点），每月动一个点。鼓励借钱盖厂，也助长炒作和涨价", 1, 5, kind="goal", can="hb_can_rate_down", act="hb_act_rate_down"),
    Order("rate_to", 3, "官定利率逐月调至{n}厘", "把利率逐月调到 n%，玩家说了具体数目时用", 1, 20, kind="goal"),
    Order("reserve_up", 4, "准备金率提{n}档", "每月动一档，每档加 5 个百分点。钱庄更稳，但各行各业立刻都缺钱", 1, 5, kind="goal", can="hb_can_reserve_up", act="hb_act_reserve_up", why=("bank", "top_reserve")),
    Order("reserve_down", 5, "准备金率降{n}档", "每月动一档，每档减 5 个百分点。市面立刻宽松，钱庄更脆", 1, 5, kind="goal", can="hb_can_reserve_down", act="hb_act_reserve_down", why=("bank", "low_reserve")),
    Order("margin_up", 6, "炒股保证金提{n}档", "每月动一档，每档加 10 个百分点。只管借钱炒股的人，几乎不伤工厂；提太猛会逼人卖股", 1, 5, kind="goal", can="hb_can_margin_up", act="hb_act_margin_up", why=("exchange", "top_margin")),
    Order("margin_down", 7, "炒股保证金降{n}档", "每月动一档，每档减 10 个百分点。股市回暖，炒作也回来", 1, 5, kind="goal", can="hb_can_margin_down", act="hb_act_margin_down", why=("exchange", "low_margin")),
    Order("stat_up", 8, "扩充统计衙门一级", "奏报更准更快，要花开办费并常年占官力", can="hb_can_stat_up", act="hb_act_stat_up", why=("stat_max", "stat_tech", "debt_half")),
    Order("halt", 9, "停办逐月续办的利率、准备金、保证金", "先前说好逐月续办的，到此为止；已动的不退回去", kind="halt"),
    Order("bond_issue", 10, "发内债一批", "向民间借一批钱入国库，会抽走市面上的钱", can="hb_can_issue_bond", act="hb_act_issue_bond", why=("lockout", "cd_bond", "cred20", "pool", "bond_cap")),
    Order("bond_repay", 11, "还内债一批", "拿国库现银还一批内债", can="hb_can_repay_bond", act="hb_act_repay_bond", why=("no_bond", "cash")),
    Order("foreign_loan", 12, "向洋行借外债一批", "头一笔要押海关", big=True, can="hb_can_foreign_loan", act="hb_act_foreign_loan", why=("lockout", "cd_floan", "bank", "lender", "cred25", "floan_cap")),
    Order("foreign_repay", 13, "还外债一批", "拿国库现银还一批外债", can="hb_can_repay_foreign", act="hb_act_repay_foreign", why=("no_fdebt", "cash")),
    Order("print_money", 14, "加印钞票一批", "国库立刻有钱，物价随后上涨；银本位下是铸大钱，涨得更凶；金本位下不能印", big=True, can="hb_can_print_money", act="hb_act_print_money", why=("gold", "cd_print")),
    Order("grain_buy", 15, "常平仓收粮一批", "收一批粮，够吃一个月，粮价会被托高", can="hb_can_granary_buy", act="hb_act_granary_buy", why=("cd_gran", "gran_full", "cash")),
    Order("grain_sell", 16, "常平仓放粮一批", "开仓平粜一批，粮价回落，得些银子", can="hb_can_granary_sell", act="hb_act_granary_sell", why=("cd_gran", "gran_empty")),
    Order("stock_new", 17, "国库认购新股一批", "库银投给行情最好的公司，公司拿去盖厂。扶持实业用这个；库银变少，盈亏归朝廷", can="hb_can_gs_new", act="hb_act_gs_new", why=("no_house", "cd_gs", "cash_lot", "no_company"), part="gs_u"),
    Order("stock_buy", 18, "国库买入旧股一批", "跌市托价用：钱付给卖股的人，不到公司手里；股民会指望下次还有人救", can="hb_can_gs_buy", act="hb_act_gs_buy", why=("exchange", "cd_gs", "cash_lot", "gs_cap"), part="gs_u"),
    Order("stock_sell", 19, "出售官股一批", "银子回国库，股价被压低", can="hb_can_gs_sell", act="hb_act_gs_sell", why=("no_gs", "cd_gs", "no_buyer"), part="gs_u"),
    Order("std_silver", 20, "改行银本位", "三年内只能换一次本位", big=True, can="hb_can_std_silver", act="hb_act_std_silver", why=("same_silver", "cd_std", "cover5", "infl10")),
    Order("std_gold", 21, "改行金本位", "要有充足现银、没有国债、信用好", big=True, can="hb_can_std_gold", act="hb_act_std_gold", why=("same_gold", "gold_tech", "cd_std", "cover10", "principal", "cred50", "infl6")),
    Order("std_paper", 22, "改行纸币，停止兑银", "从此可以多印，信用受损", big=True, can="hb_can_std_paper", act="hb_act_std_paper", why=("same_paper", "cd_std", "cred20")),
    Order("rollover", 23, "与债主议展期", "只在还不起钱时有用：停付利息一年，滚入本金", big=True, kind="crisis", can="hb_can_rollover", act="hb_do_rollover", why=("can_pay", "cd_roll", "cred15")),
    Order("pledge", 24, "抵押税关，向洋行急借", "只在还不起钱时有用：先押关税，后押盐税", big=True, kind="crisis", can="hb_can_pledge", act="hb_do_pledge", why=("can_pay", "lockout", "lender", "pledged")),
    Order("suspend", 25, "停兑，急印钞票", "只在还不起钱时有用：停止兑换，一口气印 GDP 的 3%", big=True, kind="crisis", can="hb_can_print", act="hb_do_print", why=("can_pay", "cd_print")),
    Order("default", 26, "赖账", "只在还不起钱时有用：内外债打折不认，五年借不到钱，钱庄倒一片", big=True, kind="crisis", can="", act="hb_do_default", why=("can_pay",)),
    Order("del_money", 30, "钱法", "利率、准备金、保证金交属官代办（n=1）或收回自己管（n=0）", 0, 1, kind="switch", can="hb_can_del_money", act="hb_act_del_money"),
    Order("del_debt", 31, "国债", "发债还债交属官代办（n=1）或收回（n=0）", 0, 1, kind="switch", can="hb_can_del_debt", act="hb_act_del_debt"),
    Order("del_gran", 32, "仓储", "收粮放粮交属官代办（n=1）或收回（n=0）", 0, 1, kind="switch", can="hb_can_del_gran", act="hb_act_del_gran"),
    Order("pol_money", 40, "钱法", "钱法属官的方针：1 稳物价 2 保增长 3 防泡沫。委派之后才起作用", 1, 3, kind="policy", can="hb_can_pol_money", act="hb_act_pol_money"),
    Order("pol_debt", 41, "国债", "国债属官的方针：1 少借 2 量入为出 3 放手借。委派之后才起作用", 1, 3, kind="policy", can="hb_can_pol_debt", act="hb_act_pol_debt"),
    Order("del_prov", 33, "各省", "留成、调任督抚、协饷、查账交属官代办（n=1）或收回（n=0）", 0, 1, kind="switch", can="hb_can_del_prov", act="hb_act_del_prov", part="keep"),
    Order("pol_prov", 43, "各省", "各省属官的方针：1 收权 2 放权 3 看省下菜。委派之后才起作用", 1, 3, kind="policy", can="hb_can_pol_prov", act="hb_act_pol_prov", part="keep"),
    Order("keep_up", 50, "加各省留成一档", "税多留给地方：地方有劲办事，也更有本钱抗命", can="hb_can_keep_up", act="hb_act_keep_up", why=("keep_top", "cd_keep"), part="keep"),
    Order("keep_down", 51, "减各省留成一档", "税多收归朝廷：地方听话但穷，离心，瞒报更狠", can="hb_can_keep_down", act="hb_act_keep_down", why=("keep_low", "cd_keep"), part="keep"),
    Order("goal_out", 52, "督抚考成改重产出", "各省抢着办厂，容易一窝蜂", can="hb_can_goal_out", act="hb_act_goal_out", why=("same_goal",), part="keep"),
    Order("goal_calm", 53, "督抚考成改重安定", "各省求稳，出了事也容易捂着", can="hb_can_goal_calm", act="hb_act_goal_calm", why=("same_goal",), part="keep"),
    Order("quota_up", 60, "加投资定额一成", "只在指令经济下有用：国家多盖厂，百姓日用更缺", can="hb_can_quota_up", act="hb_act_quota_up", why=("no_plan", "cd_quota", "quota_top"), part="quota"),
    Order("quota_down", 61, "减投资定额一成", "只在指令经济下有用：少盖厂，多出日用", can="hb_can_quota_down", act="hb_act_quota_down", why=("no_plan", "cd_quota", "quota_low"), part="quota"),
    Order("comp", 62, "停市前的旧股", "股市将停之前先定：赎买（n=1，朝廷背债）或作废（n=0，东家倾家）", 0, 1, big=True, kind="switch", can="hb_can_comp", act="hb_act_comp", part="comp"),
    Order("repud", 63, "公社立后的外债", "认（n=0）或不认（n=1）。公社一立当月照办，不可收回", 0, 1, big=True, kind="switch", can="hb_can_repud", act="hb_act_repud", part="repud"),
    Order("p_auto", 54, "督抚出缺", "由朝廷自动任命（n=1）或由君上亲自挑选（n=0）", 0, 1, kind="switch", can="hb_can_p_auto", act="hb_act_p_auto", part="p_auto"),
    Order("p_avoid", 55, "督抚回避本籍", "立此规矩（n=1）或废除（n=0）", 0, 1, kind="switch", can="hb_can_p_avoid", act="hb_act_p_avoid", part="p_avoid"),
    Order("p_way", 56, "各省办厂", "新厂怎么办：0 听督抚 1 官办 2 官督商办 3 商办", 0, 3, kind="policy", can="hb_can_p_way", act="hb_act_p_way", part="p_way"),
    Order("p_cap", 57, "各省借债", "省债上限：1 从紧 2 照旧 3 从宽", 1, 3, kind="policy", can="hb_can_p_cap", act="hb_act_p_cap", part="p_cap"),
    Order("p_diet", 58, "请领地议会点头", "有领地议会时，花钱换各省同意", can="hb_can_p_diet", act="hb_act_p_diet", part="p_way"),
    Order("pm_aid_pol", 70, "各省协饷", "富省帮穷省的章程：0 不派 1 量力 2 多派", 0, 2, kind="policy", can="hb_can_pm_aid_pol", act="hb_act_pm_aid_pol", part="pm_aid_pol"),
    Order("lijin_ban", 71, "全国裁撤厘金", "各省不许再抽过路税，五年内不能再改", big=True, can="hb_can_pm_lijin_ban", act="hb_act_pm_lijin_ban", part="pm_lijin_pol"),
    Order("lijin_allow", 72, "准各省抽厘金", "许各省抽过路税，五年内不能再改", big=True, can="hb_can_pm_lijin_allow", act="hb_act_pm_lijin_allow", part="pm_lijin_pol"),
    Order("ping", 99, "试令", "只试传递是否畅通，什么也不改", kind="ping", hidden=True),
    Order("pol_gran", 42, "仓储", "仓储属官的方针：1 平粮价 2 多备荒。委派之后才起作用", 1, 2, kind="policy", can="hb_can_pol_gran", act="hb_act_pol_gran"),
]
CHOICE = {"comp": ("一概作废", "由朝廷赎买"), "repud": ("照认", "概不承认"), "p_auto": ("由君上亲选", "由朝廷自动任命"), "p_avoid": ("一条废除", "立为规矩")}  # 不是委派的拨动，另有说法
ORDERS = {o.name: o for o in _A}
BY_CODE = {o.code: o for o in _A}

# 缘由：编号、模组里的查法、对玩家的说法
WHY = {
    "no_plan": (66, "NOT = { var:hb_pool_off = 1 }", "并非指令经济，没有投资定额可定"),
    "cd_quota": (67, "has_variable = hb_cd_quota", "定额改过不满三月"),
    "quota_top": (68, "var:hb_quota >= 90", "定额已到顶"),
    "quota_low": (69, "var:hb_quota <= 10", "定额已到底"),
    "bank": (21, "hb_has_bank = no", "国中尚无银行，无从措手"),
    "exchange": (22, "hb_has_exchange = no", "国中尚无股票交易所，无从措手"),
    "top_reserve": (23, "var:hb_reserve >= 50", "准备金已提到顶"),
    "low_reserve": (24, "var:hb_reserve <= 5", "准备金已降到底"),
    "top_margin": (25, "var:hb_margin >= 100", "保证金已提到顶"),
    "low_margin": (26, "var:hb_margin <= 10", "保证金已降到底"),
    "debt_half": (27, "scaled_debt >= 0.5", "国债过重，无力添设衙门"),
    "lockout": (28, "has_variable = hb_lockout", "前番赖账，至今无人肯借"),
    "cd_bond": (29, "has_variable = hb_cd_bond", "上一批内债发出不足三月"),
    "cd_floan": (30, "has_variable = hb_cd_floan", "上一笔外债借来不足半年"),
    "lender": (31, "hb_has_lender = no", "眼下没有洋行肯放款"),
    "cred15": (32, "var:hb_cred < 15", "朝廷信用不足"),
    "cred20": (32, "var:hb_cred < 20", "朝廷信用不足"),
    "cred25": (32, "var:hb_cred < 25", "朝廷信用不足"),
    "cred50": (32, "var:hb_cred < 50", "朝廷信用不足"),
    "stat_max": (49, "var:hb_stat >= 3", "统计衙门已到顶级"),
    "stat_tech": (50, "NOT = { has_technology_researched = central_archives }", "国中学问未到，再扩也无人会办"),
    "pool": (51, "investment_pool < { value = hb_sv_lot_floor multiply = 2 }", "民间闲银不足，发了也没人买"),
    "bond_cap": (52, "var:hb_bond >= { value = hb_sv_bond_cap subtract = hb_sv_lot_floor }", "内债已借到头"),
    "floan_cap": (53, "always = yes", "外债已借到头"),
    "cover5": (54, "hb_sv_cover < 5", "库中现银不够兑换"),
    "cover10": (54, "hb_sv_cover < 10", "库中现银不够兑换"),
    "gold_tech": (55, "NOT = { has_technology_researched = international_exchange_standards } NOT = { AND = { has_technology_researched = currency_standards has_technology_researched = central_banking } }", "国中学问未到，立不起金本位"),
    "no_bond": (34, "var:hb_bond <= 1", "并无内债可还"),
    "no_fdebt": (35, "var:hb_fdebt <= 1", "并无外债可还"),
    "cash": (36, "always = yes", "国库现银不够"),
    "gold": (37, "var:hb_std = 2", "金本位下不得加印"),
    "cd_print": (38, "has_variable = hb_cd_print", "上一批钞票印出未久"),
    "cd_gran": (39, "has_variable = hb_cd_gran", "仓储两月之内只能收放一次"),
    "gran_full": (40, "var:hb_gran > 23", "仓廪已满"),
    "gran_empty": (41, "var:hb_gran < 1", "仓中无粮"),
    "same_silver": (42, "var:hb_std = 1", "本就是银本位"),
    "same_gold": (42, "var:hb_std = 2", "本就是金本位"),
    "same_paper": (42, "var:hb_std = 3", "本就是纸币"),
    "cd_std": (43, "has_variable = hb_cd_std", "换本位不满三年，不可再换"),
    "infl6": (44, "var:hb_infl >= 6", "物价涨得太快"),
    "infl10": (44, "var:hb_infl >= 10", "物价涨得太快"),
    "principal": (45, "principal > 0", "国债未清"),
    "keep_top": (57, "var:hb_keep >= 60", "留成已加到顶"),
    "keep_low": (58, "var:hb_keep <= 5", "留成已减到底"),
    "cd_keep": (59, "has_variable = hb_cd_keep", "留成才动过不久"),
    "same_goal": (42, "has_variable = hb_p_ready", "本就如此考成"),
    "no_house": (60, "hb_has_bank = no hb_has_exchange = no", "国中既无银行也无交易所，股票无处可认"),
    "no_company": (61, "always = yes", "眼下没有公司招股"),
    "cash_lot": (36, "gold_reserves < hb_sv_gs_lot", "国库现银不够"),
    "gs_cap": (62, "always = yes", "官股已近市面两成，不宜再买"),
    "cd_gs": (63, "has_variable = hb_cd_gs", "官股一月只能动一次"),
    "no_gs": (64, "var:hb_gs_val < 1000", "手里没有官股可卖"),
    "no_buyer": (65, "always = yes", "市面上没人接得下"),
    "can_pay": (46, "hb_cannot_pay = no", "朝廷眼下还得起钱，用不着走这一步"),
    "cd_roll": (47, "has_variable = hb_cd_roll", "三年内已议过一次展期"),
    "pledged": (48, "has_variable = hb_pledged var:hb_pledged >= 2", "能押的税都押出去了"),
}
WHY_TEXT = {c: t for c, _, t in WHY.values()} | {42: "本来就是如此"}
DONE, SAME, WAIT, GOING, UNKNOWN, RANGE, CLOSED, AGAIN, REFUSED = 1, 2, 3, 4, 5, 6, 7, 8, 20
RESULT = {DONE: "已办", SAME: "本已如此，未再动", WAIT: "本月已动过一回，自下月起逐月续办", GOING: "已起头，逐月续办", UNKNOWN: "未办：户部不认得这道令，模组或许是旧版",
          RANGE: "未办：数目不合规矩", CLOSED: "未办：这门差事尚未开办", AGAIN: "同一道刚办过，未再办", REFUSED: "未办：户部以为条件未备"}
SLOTS = 8  # 模组里留存最近几道的结果


# ---------- 校验 ----------
def check(raw) -> dict | None:
    """模型给的一条，合规则返回 {"cmd", "n"}，否则 None。只认表里的名字和范围内的整数。"""
    if not isinstance(raw, dict) or not isinstance(raw.get("cmd"), str):
        return None
    o = ORDERS.get(raw["cmd"])
    if not o:
        return None
    if not o.hi:
        return {"cmd": o.name, "n": 0}
    n = raw.get("n")
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    if type(n) is not int or not o.lo <= n <= o.hi:
        return None
    return {"cmd": o.name, "n": n}


RIVALS = [{"rate_up", "rate_down", "rate_to"}, {"reserve_up", "reserve_down"}, {"margin_up", "margin_down"}, {"grain_buy", "grain_sell"},
          {"std_silver", "std_gold", "std_paper", "suspend"}, {"bond_issue", "bond_repay"}, {"foreign_loan", "foreign_repay"}, {"keep_up", "keep_down"}, {"stock_new", "stock_buy", "stock_sell"}, {"goal_out", "goal_calm"}]


def screen(raws, limit=5) -> tuple[list[dict], int]:
    """返回（合规的手令，弃去的条数）。同一件事只留头一条，免得自相矛盾。"""
    good, seen, bad = [], set(), 0
    for raw in raws if isinstance(raws, list) else []:
        d = check(raw)
        if not d or ORDERS[d["cmd"]].hidden or len(good) >= limit:
            bad += 1
            continue
        keys = {d["cmd"]} | {f"#{i}" for i, g in enumerate(RIVALS) if d["cmd"] in g}
        if keys & seen:
            bad += 1
            continue
        seen |= keys
        good.append(d)
    return good, bad


CN = "零一二三四五六七八九十"


def cn(n: int) -> str:
    return CN[n] if n <= 10 else "十" + (CN[n - 10] if n < 20 else "") if n < 20 else CN[n // 10] + "十" + (CN[n % 10] if n % 10 else "")


def _costs() -> dict[str, list[str]]:
    """代价以 design/代价表*.md 为准，这里不另写一份。返回 登记名 → [谁得, 谁担, 几时, 怎么还]；标“待补”的不收。"""
    files = sorted((paths.ROOT / "design").glob("代价表*.md"))
    key = tuple((f.name, f.stat().st_mtime_ns) for f in files)
    if _costs.__dict__.get("key") != key:
        rows = {}
        for f in files:
            for line in f.read_text(encoding="utf-8").splitlines():
                c = [x.strip() for x in line.strip().strip("|").split("|")]
                if len(c) == 8 and re.fullmatch(r"`hb_[\w.]+`", c[0]) and c[7] == "合格":
                    rows[c[0].strip("`")] = [re.sub(r"（只在说明里）", "", x) for x in c[1:5]]
        _costs.key, _costs.rows = key, rows
    return _costs.rows


STEP = {"rate": 1, "reserve": 5, "margin": 10}


def _months(d: dict, hb: dict) -> int:
    """逐月续办的要几个月；一月办完的为 1。"""
    if ORDERS[d["cmd"]].kind != "goal":
        return 1
    return round(abs(d["n"] - hb["rate"])) if d["cmd"] == "rate_to" and "rate" in hb else d["n"]


def cost(d: dict, hb: dict) -> str:
    """这道令谁吃亏、几时应验。表里没写妥的，返回空串，不替它编。"""
    o, n = ORDERS[d["cmd"]], d["n"]
    act = f"{o.act}_{n}" if o.kind == "policy" else o.act
    if o.name == "rate_to":
        now = hb.get("rate", n)
        act = "hb_act_rate_up" if n > now else "hb_act_rate_down" if n < now else ""
    row = _costs().get(act)
    if not row:
        return ""
    if o.kind == "switch" and not n and o.name not in CHOICE:
        return "：" + row[3]
    return "落在：" + row[1] + (f"（{row[2]}）" if len(row[2]) <= 24 else "")


def say(d: dict, hb: dict | None = None) -> str:
    """手令的奏折说法。由程序照表写，不用模型的话，所以说的必与做的一致。给出 hb（户部现数）时，连工期与代价一并念。"""
    if hb is not None:
        m, c = _months(d, hb), cost(d, hb)
        return say(d) + (f"（每月一档，约{'两' if m == 2 else cn(m)}个月办完，中途说声“停办”便止）" if m > 1 else "") + (f"。代价{c}" if c else "")
    o, n = ORDERS[d["cmd"]], d["n"]
    if o.kind == "switch":
        return f"{o.text}{CHOICE[o.name][n]}" if o.name in CHOICE else f"{o.text}一事，{SWITCH[n]}"
    if o.kind == "policy":
        return f"{o.text}方针定为“{POLICY[o.name][n - o.lo]}”"
    return o.text.format(n=cn(n))


def result(value: float) -> tuple[int, str]:
    """模组里一格结果 → （序号，说法）。一格＝序号×1000 ＋ 结果码。"""
    seq, r = divmod(round(value), 1000)
    return seq, RESULT.get(r) or (f"未办：{WHY_TEXT[r]}" if r in WHY_TEXT else RESULT[REFUSED])


# ---------- 编码 ----------
def word(d: dict) -> str:
    """手令在模组里的名字，如 rate_up_3。"""
    return d["cmd"] + (f"_{d['n']}" if ORDERS[d["cmd"]].hi else "")


TABS = {"money": "钱法", "purse": "国库", "grain": "仓储本位", "prov": "各省"}


def tab(o: Order) -> str:
    """在手令小窗的哪一页。"""
    if o.part and o.part not in ("gs_u", "quota", "comp", "repud"):
        return "prov"
    return "money" if o.code <= 9 or o.name in ("del_money", "pol_money", "quota_up", "quota_down") else \
        "grain" if o.name in ("grain_buy", "grain_sell", "del_gran", "pol_gran") or 20 <= o.code <= 26 else "purse"


def choice(o: Order, n: int) -> str:
    """小窗里那个钮上的字。"""
    return CHOICE.get(o.name, SWITCH)[n] if o.kind == "switch" else POLICY[o.name][n - o.lo] if o.kind == "policy" else str(n) if o.hi else "办"


def label(o: Order) -> str:
    """小窗里那一行的名目。"""
    return "停办逐月续办" if o.kind == "halt" else o.text + "方针" if o.kind == "policy" else o.text.replace("{n}厘", "（厘）").replace("{n}档", "（档）") if o.hi else o.text


def where(d: dict) -> str:
    """指给玩家看：在小窗哪一页、哪一行、点哪个钮。"""
    o = ORDERS[d["cmd"]]
    return f"“{TABS[tab(o)]}”页，{label(o)}，点“{choice(o, d['n'])}”"


def words() -> dict[str, tuple[int, int]]:
    """户部认得的全部词 → （指令号，参数）。"""
    return {word({"cmd": o.name, "n": n}): (o.code, n) for o in _A if not o.hidden for n in range(o.lo, o.hi + 1)}


def encode(cmd: str, n: int, seq: int) -> str:
    d = check({"cmd": cmd, "n": n})
    if not d or not 0 < seq < 10**6:
        raise ValueError("不在表内的手令")
    body = ORDERS[cmd].code * 10**8 + d["n"] * 10**6 + seq
    return f"{body:010d}{(body + SALT) % 97:02d}"


def decode(code: str) -> tuple[int, int, int] | None:
    """与模组里的拆法相同，供测试对照。"""
    if not (code.isascii() and code.isdigit() and len(code) == 12):
        return None
    body, c = divmod(int(code), 100)
    return (body // 10**8, body // 10**6 % 100, body % 10**6) if (body + SALT) % 97 == c else None


# ---------- 传递 ----------
class Undelivered(Exception):
    """message 可以直接给玩家看。"""


def deliver(code: str, hwnd=None, owner="player"):
    """把一道手令投给游戏窗口。不动前台，不碰键盘状态。

    默认只认玩家自己开的游戏；要投给测试局，须同时写明窗口和 owner="test"，两边对不上就不投。
    """
    if not decode(code):
        raise ValueError(code)
    hwnd = hwnd or winapi.find_window()
    if not hwnd:
        raise Undelivered("游戏未在运行，手令无处可递。")
    pid = winapi.pid_of(hwnd)
    if winapi.exe_of(pid) != winapi.GAME_EXE or winapi.whose(pid) != owner:
        raise Undelivered("认不准这是君上自己的游戏，手令未递。")
    if owner == "player" and not winapi.wait_front(hwnd):  # 游戏不在前台时不理会按键
        raise Undelivered("游戏不在前台，手令未递。请回到游戏后再吩咐。")
    winapi.wait_no_modifiers()  # 玩家正按着 Ctrl 之类时，键会被当成组合键
    for k in ["open", *code, "close"]:
        if winapi.pid_of(hwnd) != pid:  # 窗口没了，或句柄已归别的程序
            raise Undelivered("手令递到一半，游戏已关。")
        if not winapi.tap(hwnd, KEYS[k]):
            raise Undelivered("游戏窗口拒收手令。若游戏是以管理员身份运行的，史官也须如此。")


KEYS = {**{str(i): 0x7C + i for i in range(10)}, "open": 0x86, "close": 0x87}  # F13 至 F22 为数字，F23 起、F24 止


# ---------- 台账 ----------
def _seq(seen: int = 0) -> int:
    """下一个序号，全局只增；存档里若见过更大的，以存档为准。"""
    import json
    p = paths.DATA_DIR / "orders_seq.json"
    try:
        last = int(json.loads(p.read_text(encoding="utf-8"))["last"])
    except (OSError, ValueError, KeyError, TypeError):
        last = 0
    n = max(last, int(seen)) + 1
    paths.write_json(p, {"last": n})
    return n


class Ledger:
    """一局游戏的手令台账：发出、送达、结果。"""

    def __init__(self, folder):
        import json
        self.path = folder / "orders.json"
        try:
            self.rows: list[dict] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.rows = []

    def save(self):
        paths.write_json(self.path, self.rows[-200:])

    def issue(self, ds: list[dict], date: str, hb: dict, by_hand=False) -> list[dict]:
        """hb 是最近存档里户部的数目：序号须大过户部见过的；点选的则记下此前已办过几词。"""
        new = [{"cmd": d["cmd"], "n": d["n"], "date": date, "real": time.time(), "tries": 0,
                **({"state": "told", "after": hb.get("sec_wn", 0)} if by_hand else {"state": "new", "seq": _seq(hb.get("sec_seq", 0))})} for d in ds]
        self.rows += new
        self.save()
        return new

    def send(self, rows: list[dict], post=deliver):
        """依次投递；投不出去就抛出 Undelivered，已投的不受影响。"""
        try:
            for r in rows:
                post(encode(r["cmd"], r["n"], r["seq"]))
                r["state"], r["tries"], r["sent"] = "sent", r["tries"] + 1, time.time()
        except Undelivered:
            for r in rows:
                if r["state"] == "new":
                    r["state"] = "lost"
            raise
        finally:
            self.save()

    def settle(self, hb: dict) -> tuple[list[tuple[dict, str]], list[dict]]:
        """对照新存档，返回（已有回音的 [(手令, 说法)]，没有回音而应重发的）。"""
        got = {}
        for i in range(1, SLOTS + 1):
            v = hb.get(f"sec_l{i}")
            if v:
                s, t = result(v)
                got[s] = t
        told, again = [], []
        clicked = [divmod(round(hb[f"sec_w{i}"]), 100000) for i in range(SLOTS, 0, -1) if hb.get(f"sec_w{i}")]  # （第几词，指令×1000＋结果），旧的在前
        used = {r["word_no"] for r in self.rows if "word_no" in r}
        for r in self.rows:
            if r["state"] == "told":
                hit = next(((k, v) for k, v in clicked if k > r["after"] and k not in used and v // 1000 == ORDERS[r["cmd"]].code), None)
                if hit:
                    used.add(hit[0])
                    r["word_no"], r["state"], r["result"] = hit[0], "done", result(hit[1] % 1000)[1]
                else:
                    r["tries"] += 1
                    if r["tries"] < 3:  # 或许还没来得及点
                        continue
                    r["state"], r["result"] = "lost", "未办：户部未见有人点这道手令"
                told.append((r, r["result"]))
                continue
            if r["state"] != "sent":
                continue
            if r["seq"] in got:
                r["state"], r["result"] = "done", got[r["seq"]]
                told.append((r, got[r["seq"]]))
            elif hb.get("sec_seq", 0) >= r["seq"] or r["tries"] >= 3:
                r["state"], r["result"] = "lost", "未见回音，恐未递到，请再吩咐一次"
                told.append((r, r["result"]))
            else:
                again.append(r)  # 或许存档在前、手令在后；同号重发，办过的不会再办
        self.save()
        return told, again

    def void(self):
        """读了旧档：在途的手令作废，免得重发到旧局里去。"""
        for r in self.rows:
            if r["state"] in ("sent", "told"):
                r["state"] = "void"
        self.save()
