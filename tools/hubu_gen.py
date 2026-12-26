"""把 tools/hubu_sim.py 里的 core()、deputy()、livelihood() 逐句译成 mod/hubu/common/scripted_effects/hb_model.txt，保证脚本与双胞胎是同一套方程。

用法：python -X utf8 tools/hubu_gen.py   （改了这些函数之后重跑；hb_model.txt 不要手改）
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPS = {ast.Add: "add", ast.Sub: "subtract", ast.Mult: "multiply", ast.Div: "divide", ast.Mod: "modulo"}
CMP = {ast.Lt: "<", ast.Gt: ">", ast.LtE: "<=", ast.GtE: ">=", ast.Eq: "=", ast.NotEq: "!="}


def num(v): return f"{v:.5f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def atom(e):
    """数、局部量、国家变量可以直接写；其余返回 None"""
    if isinstance(e, ast.Constant): return num(e.value)
    if isinstance(e, ast.UnaryOp) and isinstance(e.operand, ast.Constant): return "-" + num(e.operand.value)
    if isinstance(e, ast.Name): return "local_var:hb_" + e.id
    if isinstance(e, ast.Attribute): return "var:hb_" + e.attr


def val(e): return atom(e) or "{ " + " ".join(chain(e)) + " }"


def chain(e):
    """算式 → 从左到右依次执行的一串运算"""
    a = atom(e)
    if a: return ["value = " + a]
    if isinstance(e, ast.BinOp):
        l, op, r = e.left, type(e.op), e.right
        # 乘除只作用于紧邻的一项；左边是一串时，它本来就该先算完
        return chain(l) + [f"{OPS[op]} = {val(r)}"]
    f, a = e.func.id, e.args
    if f == "cl": return chain(a[0]) + ["min = " + val(a[1]), "max = " + val(a[2])]
    if f == "max":
        x, y = (a[1], a[0]) if isinstance(a[0], ast.Constant) else a
        return chain(x) + ["min = " + val(y)]
    raise ValueError(ast.dump(e))


def cond(e):
    if isinstance(e, ast.BoolOp):
        k = "AND" if isinstance(e.op, ast.And) else "OR"
        return k + " = { " + " ".join(cond(v) for v in e.values) + " }"
    l, r = atom(e.left), atom(e.comparators[0])
    assert l and r, ast.unparse(e)
    return f"{l} {CMP[type(e.ops[0])]} {r}"


def block(body, src, ind, last):
    out, t = [], "\t" * ind
    for n in body:
        for i in range(last[0], n.lineno - 1):  # 照抄注释与空行
            c = src[i].strip()
            if c.startswith("#"): out.append(t + c)
            elif not c and out and out[-1]: out.append("")
        last[0] = n.lineno
        if isinstance(n, ast.Return): continue
        if isinstance(n, ast.If): out += branch(n, src, ind, last, "if")
        else:
            x = n.targets[0]; loc = isinstance(x, ast.Name)
            out.append(f"{t}{'set_local_variable' if loc else 'set_variable'} = {{ name = hb_{x.id if loc else x.attr} value = {val(n.value)} }}")
    return out


def branch(n, src, ind, last, word):
    t = "\t" * ind
    out = [f"{t}{word} = {{", f"{t}\tlimit = {{ {cond(n.test)} }}"] + block(n.body, src, ind + 1, last) + [t + "}"]
    if n.orelse: out += branch(n.orelse[0], src, ind, last, "else_if")
    return out


def main():
    text = (ROOT / "tools/hubu_sim.py").read_text(encoding="utf-8")
    fns = {n.name: n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}
    out = ["# 由 tools/hubu_gen.py 从 tools/hubu_sim.py 的 core()、deputy()、livelihood() 生成，请勿手改；要调参数，改那边再重新生成", "# 都在国家 scope"]
    for name, eff, note in (("core", "hb_model", "六刻度一个月的变化。先设好 local_var:hb_noise（−1～1）与 local_var:hb_spark（0～1）"),
                            ("deputy", "hb_deputy", "钱法属官的主意。先设好 local_var:hb_slip（0～1）；结果在 local_var:hb_sr hb_ss hb_sm（−1、0、1）"),
                            ("livelihood", "hb_livelihood", "谁得谁担：三层的得失与各家的脸色")):
        fn = fns[name]
        out += ["", "# " + note, eff + " = {"] + block(fn.body[1:], text.split("\n"), 1, [fn.body[0].end_lineno]) + ["}"]
    p = ROOT / "mod/hubu/common/scripted_effects/hb_model.txt"
    p.write_text("\n".join(out) + "\n", encoding="utf-8-sig", newline="\n")
    print("已写", p, len(out), "行")


if __name__ == "__main__": main()
