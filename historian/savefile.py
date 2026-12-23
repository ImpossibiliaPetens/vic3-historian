"""读取维多利亚3 存档，按区块惰性解析；二进制存档先由 melt 转成文本。

存档约 220MB，整体解析成对象会非常慢、非常占内存，所以这里只用字节查找定位
区块和条目，仅对真正需要的条目做完整解析。
"""
from __future__ import annotations

import io
import re
import subprocess
import zipfile
from pathlib import Path
from typing import Iterator

NONE_ID = 4294967295  # 存档里表示“无”的编号

_BINARY = b"\xad\x55"  # 二进制正文以 meta_data 的编号开头
_SECTION = re.compile(rb"\n([a-z_]+)=\{\n\tdatabase=\{\n")
_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}=])|([^\s{}="]+)')


class SaveError(Exception):
    pass


class BinarySaveError(SaveError):
    """存档是二进制格式，且未能转换。"""


def _scalar(s: str):
    if s == "yes":
        return True
    if s == "no":
        return False
    c = s[0]
    if c.isdigit() or c == "-":
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            pass
    return s


def parse(text: str):
    """把一段 Paradox 文本解析成 dict / list / 标量。重复的键会合并成列表。"""
    toks = _TOKEN.findall(text)
    pos = 0
    n = len(toks)

    def value():
        nonlocal pos
        q, sym, word = toks[pos]
        pos += 1
        if sym == "{":
            return block()
        if sym:
            raise SaveError(f"意外的符号 {sym}")
        return _scalar(word) if word else q

    def block():
        nonlocal pos
        d: dict = {}
        items: list = []
        while pos < n:
            q, sym, word = toks[pos]
            if sym == "}":
                pos += 1
                break
            if sym != "{" and pos + 1 < n and toks[pos + 1][1] == "=":
                key = word or q
                pos += 2
                v = value()
                if key in d:
                    if not isinstance(d[key], _Multi):
                        d[key] = _Multi([d[key]])
                    d[key].append(v)
                else:
                    d[key] = v
            else:
                v = value()
                if pos < n and toks[pos][1] == "=":  # 形如 { type=x }=1849.3.25
                    pos += 1
                    v = [v, value()]
                items.append(v)
        if d and items:
            d["_items"] = items
        return d if d or not items else items

    return block()


class _Multi(list):
    """同名键出现多次时的取值。"""


def as_list(v) -> list:
    if v is None or v == {}:
        return []
    return list(v) if isinstance(v, list) else [v]


def read_body(path: Path) -> bytes:
    """存档正文，解开压缩但不转换格式。"""
    raw = Path(path).read_bytes()
    if raw[:3] != b"SAV":
        raise SaveError("不是维多利亚3 存档")
    if raw.find(b"PK\x03\x04", 0, 1 << 20) >= 0:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            return z.read("gamestate")
    return raw[raw.index(b"\n") + 1:]


class SaveFile:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self._read(self.path)
        self._sections: dict[str, tuple[int, int]] | None = None

    @staticmethod
    def _read(path: Path) -> bytes:
        body = read_body(path)
        if body[:2] == _BINARY:
            from . import melt
            try:
                body = melt.to_text(body)
            except (melt.MeltError, OSError, subprocess.SubprocessError) as e:
                raise BinarySaveError(f"存档是二进制格式，转换未成：{e}") from e
        if b"\r\n" in body[:2000]:
            body = body.replace(b"\r\n", b"\n")
        return b"\n" + body

    def head(self, key: str) -> str | None:
        m = re.search(rb"\n" + key.encode() + rb"=([^\n{]+)\n", self.data[:200_000])
        return m.group(1).decode().strip('"') if m else None

    def block(self, key: str):
        """解析一个不大的顶层区块，如 meta_data、previous_played。"""
        i = self.data.find(b"\n" + key.encode() + b"={")
        if i < 0:
            return None
        j = self.data.find(b"\n}\n", i)
        return parse(self.data[i:j + 2].decode("utf-8", "replace"))[key]

    @property
    def sections(self) -> dict[str, tuple[int, int]]:
        if self._sections is None:
            marks = [(m.group(1).decode(), m.start(), m.end()) for m in _SECTION.finditer(self.data)]
            self._sections = {}
            for i, (name, _, end) in enumerate(marks):
                stop = marks[i + 1][1] if i + 1 < len(marks) else len(self.data)
                self._sections.setdefault(name, (end, stop))
        return self._sections

    def raw_entries(self, section: str, contains: bytes | None = None) -> Iterator[tuple[int, bytes]]:
        """逐条给出 (编号, 原始字节)。contains 用于在解析前快速过滤。"""
        if section not in self.sections:
            return
        pos, stop = self.sections[section]
        data = self.data
        while pos < stop:
            eol = data.find(b"\n", pos, stop)
            if eol < 0:
                return
            line = data[pos:eol]
            key, eq, rest = line.partition(b"=")
            if not eq or not key.isdigit():
                return  # 到了 database 的结尾
            if rest != b"{":  # 形如 16777218=none
                pos = eol + 1
                continue
            end = data.find(b"\n}\n", eol - 1, stop)
            if end < 0:
                return
            if contains is None or data.find(contains, eol, end + 1) >= 0:
                yield int(key), data[eol:end + 1]
            pos = end + 3

    def entries(self, section: str, contains: bytes | None = None) -> Iterator[tuple[int, dict]]:
        for k, raw in self.raw_entries(section, contains):
            v = parse(raw.decode("utf-8", "replace"))
            yield k, v if isinstance(v, dict) else {}
