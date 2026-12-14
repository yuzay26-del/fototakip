#!/usr/bin/env python3
"""Tarayıcıdaki çevrilmemiş Türkçe JavaScript dizelerini listeler."""

import re
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("app.js", "takip.js", "teklif.js", "dogrula.js", "imza.js")
TURKISH = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
ESCAPE = re.compile(r"\\(u[\da-fA-F]{4}|x[\da-fA-F]{2}|\n|.)", re.DOTALL)
JS_TOKEN = re.compile(r"""
    (?P<space>\s+|//[^\n]*|/\*[\s\S]*?\*/)
    |(?P<string>'(?:\\[\s\S]|[^'\\])*'|"(?:\\[\s\S]|[^"\\])*")
    |(?P<word>[\w$]+)|(?P<punct>=>|.)
""", re.VERBOSE)
REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\r\n])*\]|[^/\\\[\r\n])+/[a-z]*")
REGEX_AFTER = {"", "(", "[", "{", "=", ":", ",", ";", "!", "?", "=>", "return", "throw", "case", "&&", "||"}
TEMPLATE_PART = re.compile(r"(?:\\[\s\S]|\$(?!\{)|[^\\`$])*")
# İş numarasının sunucuda da kullanılan sabit öneki bir kimliktir.
ALLOWED = {("app.js", "İE-"), ("app.js", " · İE-")}


class Token(NamedTuple):
    kind: str
    value: str
    line: int


def decode(text):
    escapes = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "\n": ""}

    def replace(match):
        value = match[1]
        if len(value) > 1:
            return chr(int(value[1:], 16))
        return escapes.get(value, value)

    return ESCAPE.sub(replace, text)


def tokens(source):
    result = []
    pos = 0
    line = 1

    def take(end):
        nonlocal pos, line
        line += source.count("\n", pos, end)
        pos = end

    def template():
        start = line
        take(pos + 1)
        piece = TEMPLATE_PART.match(source, pos)
        if source.startswith("`", piece.end()):
            result.append(Token("string", decode(piece[0]), start))
            take(piece.end() + 1)
            return
        result.append(Token("punct", "`", start))
        while pos < len(source):
            part = TEMPLATE_PART.match(source, pos)
            result.append(Token("template", decode(part[0]), line))
            take(part.end())
            if not source.startswith("${", pos):
                take(pos + 1)
                result.append(Token("punct", "`", line))
                return
            result.append(Token("punct", "(", line))
            take(pos + 2)
            code(in_template=True)

    def code(in_template=False):
        braces = 0
        while pos < len(source):
            match = JS_TOKEN.match(source, pos)
            kind, value = match.lastgroup, match[0]
            if kind == "space":
                take(match.end())
                continue
            if value == "`":
                template()
                continue
            if value == "/" and (not result or result[-1].value in REGEX_AFTER
                                 or source[pos - 1:pos] in ("&", "|", "~")):
                regex = REGEX.match(source, pos)
                if regex:
                    result.append(Token("regex", "", line))
                    take(regex.end())
                    continue
            if value == "}" and in_template and not braces:
                take(match.end())
                result.append(Token("punct", ")", line))
                return
            if value == "{":
                braces += 1
            elif value == "}":
                braces -= 1
            result.append(Token(kind, decode(value[1:-1]) if kind == "string" else value, line))
            take(match.end())

    code()
    return result


def translation_keys(items):
    return {i for i in range(2, len(items) - 1)
            if items[i].kind == "string" and items[i - 1].value == "("
            and items[i - 2].kind == "word" and items[i - 2].value == "t"
            and items[i + 1].value in (",", ")")}


def findings():
    for name in PAGES:
        items = tokens((ROOT / "web" / name).read_text(encoding="utf-8"))
        keys = translation_keys(items)
        for i, item in enumerate(items):
            if item.kind in ("string", "template") and TURKISH.search(item.value) and i not in keys:
                if (name, item.value) not in ALLOWED:
                    yield name, item.line, item.value


if __name__ == "__main__":
    issues = list(findings())
    for name, line, value in issues:
        print(f"web/{name}:{line}: {value!r}")
    raise SystemExit(bool(issues))
