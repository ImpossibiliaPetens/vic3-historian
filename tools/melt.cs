// 把维多利亚3 的二进制存档正文转成与游戏文本存档同样排版的文本。
//   melt.exe <对照表> <二进制正文> <输出>          转换；标准输出给出不认识的编号个数
//   melt.exe learn <二进制正文> <文本正文> <对照表>  用同一局面的两种存档逐项对齐，得出“编号 → 名称”
// 用 .NET Framework 自带的 csc 编译，不需要另装东西。
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;

static class Melt {
    const int EQ = 1, OPEN = 3, CLOSE = 4;
    static byte[] b; static int p, n;
    static Dictionary<int, byte[]> names = new Dictionary<int, byte[]>();
    // 同一种数值在不同字段里写法不同：日期、五位定点小数或整数，由所属字段（或上层字段）决定
    static Dictionary<int, char> kind = new Dictionary<int, char>();
    static HashSet<int> bare = new HashSet<int>();  // 文本里不加引号的字段
    static Dictionary<int, int> unknown = new Dictionary<int, int>();
    static byte[] o = new byte[1 << 26]; static int w;

    static int Peek() { return p + 1 < n ? b[p] | b[p + 1] << 8 : -1; }

    // 跳过当前记号，返回其后的位置
    static int Skip(int q) {
        int k = b[q] | b[q + 1] << 8; q += 2;
        switch (k) {
            case 0x0f: case 0x17: return q + 2 + (b[q] | b[q + 1] << 8);
            case 0x0c: case 0x0d: case 0x14: return q + 4;
            case 0x0e: return q + 1;
            case 0x167: case 0x29c: case 0x317: return q + 8;
            default: return q;
        }
    }

    static void Put(byte c) { if (w == o.Length) Array.Resize(ref o, o.Length * 2); o[w++] = c; }
    static void Put(byte[] s, int i, int l) { while (w + l > o.Length) Array.Resize(ref o, o.Length * 2); Buffer.BlockCopy(s, i, o, w, l); w += l; }
    static void Put(string s) { foreach (char c in s) Put((byte)c); }
    static void Line(int indent) { Put((byte)'\n'); for (int i = 0; i < indent; i++) Put((byte)'\t'); }

    static string Date(int v) {
        int h = v % 24, d = v / 24, y = d / 365 - 5000, r = d % 365, m = 0;
        int[] len = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
        while (r >= len[m]) r -= len[m++];
        return y + "." + (m + 1) + "." + (r + 1) + (h > 0 ? "." + h : "");
    }

    static string Fixed(long v) {
        bool neg = v < 0; ulong u = neg ? (ulong)(-v) : (ulong)v;
        string s = (u / 100000).ToString(); ulong f = u % 100000;
        if (f > 0) s += "." + f.ToString("00000").TrimEnd('0');
        return (neg ? "-" : "") + s;
    }

    static string Number(int k, int q, int ctx) {
        long v;
        switch (k) {
            case 0x0c: v = BitConverter.ToInt32(b, q); break;
            case 0x14: v = BitConverter.ToUInt32(b, q); break;
            case 0x0d: return BitConverter.ToSingle(b, q).ToString("0.000000", CultureInfo.InvariantCulture);
            case 0x0e: return b[q] != 0 ? "yes" : "no";
            case 0x29c: return BitConverter.ToUInt64(b, q).ToString();
            case 0x167: case 0x317: v = BitConverter.ToInt64(b, q); break;
            default: return null;
        }
        char c;
        if (!kind.TryGetValue(ctx, out c)) c = k == 0x0c && v >= 58692000 && v < 62196000 ? 'd' : k == 0x167 ? 'f' : 'i';
        if (c == 'd' && k == 0x0c && v > 0) return Date((int)v);
        return c == 'f' && k == 0x167 ? Fixed(v) : v.ToString();
    }

    static void Scalar(int ctx) {
        int k = Peek(), q = p + 2; p = Skip(p);
        if (k == 0x0f && !bare.Contains(ctx)) { Put((byte)'"'); Put(b, q + 2, p - q - 2); Put((byte)'"'); return; }
        if (k == 0x0f || k == 0x17) { Put(b, q + 2, p - q - 2); return; }
        string s = Number(k, q, ctx);
        if (s != null) { Put(s); return; }
        byte[] name;
        if (names.TryGetValue(k, out name)) { Put(name, 0, name.Length); return; }
        int c; unknown.TryGetValue(k, out c); unknown[k] = c + 1;
        Put("unknown_" + k.ToString("x"));
    }

    static void Value(int indent, int ctx, int depth, bool db) {
        int k = Peek();
        if (k == OPEN) { p += 2; Block(indent, ctx, depth, db); return; }
        Scalar(ctx);
        if (k == 0x243 && Peek() == OPEN) { Put((byte)' '); p += 2; Block(indent, ctx, depth, false); }  // rgb { … }
    }

    // indent 是本块所在行的缩进；内容缩进多一层。database 的条目从行首写起
    static void Block(int indent, int ctx, int depth, bool db) {
        Put((byte)'{');
        int inner = db ? 0 : indent + 1;
        bool list = false;
        if (Peek() != CLOSE && Peek() != -1) { int q = Skip(p); list = Peek() == OPEN || (b[q] | b[q + 1] << 8) != EQ; }
        while (p < n && Peek() != CLOSE) {
            if (list) Put((byte)' '); else Line(inner);
            int c = ctx, key = Peek();
            if (key == OPEN) { p += 2; Block(indent + 1, ctx, depth + 1, false); }
            else { int at = p; p = Skip(p); bool isKey = Peek() == EQ; p = at; Scalar(isKey ? -1 : ctx); if (isKey && names.ContainsKey(key)) c = key; }
            if (Peek() == EQ) { p += 2; Put((byte)'='); Value(list ? indent + 1 : inner, c, depth + 1, depth == 1 && key == dbKey); }
        }
        p += 2;
        if (list) Put((byte)' '); else Line(indent);
        Put((byte)'}');
    }
    static int dbKey = -2;

    static void Run(string table, string input, string output) {
        foreach (string l in File.ReadAllLines(table, Encoding.UTF8)) {
            if (l.Length == 0 || l[0] == '#') continue;
            string[] f = l.Split(' '); int id = Convert.ToInt32(f[0], 16);
            names[id] = Encoding.UTF8.GetBytes(f[1]);
            if (f.Length > 2) foreach (char c in f[2]) if (c == 'u') bare.Add(id); else kind[id] = c;
            if (f[1] == "database") dbKey = id;
        }
        b = File.ReadAllBytes(input); n = b.Length;
        while (p < n) {
            int key = Peek(); Scalar(-1);
            if (!names.ContainsKey(key)) key = -1;
            if (Peek() == EQ) { p += 2; Put((byte)'='); Value(0, key, 1, false); }
            Put((byte)'\n');
        }
        using (FileStream s = File.Create(output)) s.Write(o, 0, w);
        int total = 0; foreach (int c in unknown.Values) total += c;
        Console.WriteLine(unknown.Count + " " + total);
    }

    // ---------------- 学习对照表 ----------------
    static byte[] t; static int tp;
    static string Word(out bool quoted) {
        quoted = false;
        while (tp < t.Length && (t[tp] == 32 || t[tp] == 9 || t[tp] == 10 || t[tp] == 13)) tp++;
        if (tp >= t.Length) return null;
        int s = tp; byte c = t[tp];
        if (c == '{' || c == '}' || c == '=') { tp++; return ((char)c).ToString(); }
        if (c == '"') {
            tp++; while (t[tp] != '"') { if (t[tp] == '\\') tp++; tp++; }
            tp++; quoted = true; return Encoding.UTF8.GetString(t, s + 1, tp - s - 2);
        }
        while (tp < t.Length) { c = t[tp]; if (c == 32 || c == 9 || c == 10 || c == 13 || c == '{' || c == '}' || c == '=') break; tp++; }
        return Encoding.UTF8.GetString(t, s, tp - s);
    }

    static bool IsDate(string s) { int d = 0; foreach (char c in s) { if (c == '.') d++; else if (c < '0' || c > '9') return false; } return d >= 2; }

    static void Learn(string input, string text, string table) {
        b = File.ReadAllBytes(input); n = b.Length; t = File.ReadAllBytes(text);
        var votes = new Dictionary<int, Dictionary<string, int>>(); var form = new Dictionary<int, int[]>(); var quote = new Dictionary<int, int>();
        long steps = 0; int prev = -1, bad = 0; bool eq = false; var stack = new List<int>();
        while (p < n) {
            int k = Peek(), at = p, ta = tp; bool q; string x = Word(out q);
            if (x == null) break;
            p = Skip(p); steps++;
            bool sym = x.Length == 1 && !q && (x == "{" || x == "}" || x == "=");
            bool ok = k == EQ ? x == "=" && sym : k == OPEN ? x == "{" && sym : k == CLOSE ? x == "}" && sym : !sym;
            bool num = k == 0x0c || k == 0x14 || k == 0x167 || k == 0x317;
            bool plain = num || k == 0x0d || k == 0x0e || k == 0x0f || k == 0x17 || k == 0x29c;
            if (ok && k == 0x0e) ok = x == "yes" || x == "no";
            if (ok && num) ok = x[0] == '-' || x[0] >= '0' && x[0] <= '9';
            if (ok && k > 4 && !plain) ok = q || !(x[0] == '-' || x[0] >= '0' && x[0] <= '9');
            if (!ok) {
                if (++bad <= 6) Console.WriteLine("第 " + steps + " 步对不上：" + k.ToString("x") + " / " + x);
                if (!Resync(at, ta)) break;
                prev = -1; eq = false; if (stack.Count > 2) stack.RemoveRange(2, stack.Count - 2); continue;
            }
            int top = stack.Count > 0 ? stack[stack.Count - 1] : -1, ctx = eq && prev > 4 ? prev : top;
            if (k == OPEN) stack.Add(ctx);
            else if (k == CLOSE) { if (stack.Count > 0) stack.RemoveAt(stack.Count - 1); }
            else if (k > 4 && !plain) {
                Dictionary<string, int> v; if (!votes.TryGetValue(k, out v)) votes[k] = v = new Dictionary<string, int>();
                int c; v.TryGetValue(x, out c); v[x] = c + 1;
            } else if (num && ctx > 4 && !(Peek() == EQ)) {
                long v = k == 0x0c ? BitConverter.ToInt32(b, at + 2) : k == 0x14 ? BitConverter.ToUInt32(b, at + 2) : BitConverter.ToInt64(b, at + 2);
                char c = v == 0 ? '?' : v.ToString() == x ? 'i' : k == 0x167 && Fixed(v) == x ? 'f' : k == 0x0c && IsDate(x) ? 'd' : '?';
                if (c != '?') {
                    int[] m; if (!form.TryGetValue(ctx, out m)) form[ctx] = m = new int[4];
                    m[c == 'f' ? 1 : c == 'd' ? 2 : k == 0x167 ? 0 : 3]++;
                }
            }
            else if (k == 0x0f && ctx > 4 && Peek() != EQ) { int c; quote.TryGetValue(ctx, out c); quote[ctx] = c + (q ? 1 : -1); }
            if (k == EQ) eq = true; else { eq = false; prev = plain || k <= 4 ? -1 : k; }
        }
        Console.WriteLine("走了 " + steps + " 步，二进制 " + p + "/" + n + "，文本 " + tp + "/" + t.Length + "，对不上 " + bad);
        var ids = new List<int>(votes.Keys); ids.Sort(); int split = 0;
        using (var s = new StreamWriter(table, false, new UTF8Encoding(false))) {
            s.NewLine = "\n";
            foreach (int id in ids) {
                string best = null; int m = 0, sum = 0;
                foreach (var e in votes[id]) { sum += e.Value; if (e.Value > m) { m = e.Value; best = e.Key; } }
                if (m < sum) { split++; if (m * 10 < sum * 9) { Console.WriteLine("舍去 " + id.ToString("x") + " " + best + " " + m + "/" + sum); continue; } }
                string tail = ""; int[] f;
                if (form.TryGetValue(id, out f)) {
                    tail = f[2] > f[3] ? " d" : f[1] > f[0] ? " f" : f[0] > 0 ? " i" : "";
                    if (Math.Min(f[0], f[1]) * 10 > Math.Max(f[0], f[1]) || Math.Min(f[2], f[3]) * 10 > Math.Max(f[2], f[3]))
                        Console.WriteLine("数值写法不一 " + best + " " + string.Join("/", f));
                }
                int w; if (quote.TryGetValue(id, out w) && w < 0) tail = (tail == "" ? " " : tail) + "u";
                s.WriteLine(id.ToString("x") + " " + best + tail);
            }
        }
        Console.WriteLine("名称 " + ids.Count + "，有杂音 " + split);
    }

    // 两份存档并非同一刻存下，个别条目会有出入：各自跳到本条目之后，找下一个同号条目
    static bool Resync(int at, int ta) {
        // 文本条目以行首 “编号={” 开始，二进制为 u32 编号、等号、左括号
        for (int i = ta; i < t.Length - 3; i++) {
            if (t[i] != '\n' || t[i + 1] < '0' || t[i + 1] > '9') continue;
            int j = i + 1; ulong id = 0; while (t[j] >= '0' && t[j] <= '9') id = id * 10 + (ulong)(t[j++] - '0');
            if (t[j] != '=' || t[j + 1] != '{' || id < 1000) continue;
            byte[] pat = new byte[10]; pat[0] = 0x14; BitConverter.GetBytes((uint)id).CopyTo(pat, 2); pat[6] = 1; pat[8] = 3;
            for (int s = at; s < Math.Min(n - 10, at + 4000000); s++) {
                int m = 0; while (m < 10 && b[s + m] == pat[m]) m++;
                if (m == 10) { p = s; tp = i + 1; return true; }
            }
        }
        return false;
    }

    static int Main(string[] a) {
        Console.OutputEncoding = new UTF8Encoding(false);
        if (a.Length == 4 && a[0] == "learn") { Learn(a[1], a[2], a[3]); return 0; }
        if (a.Length != 3) return 2;
        Run(a[0], a[1], a[2]); return 0;
    }
}
