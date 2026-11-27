"""Tokeniser for RIMP concrete syntax."""

import re
from dataclasses import dataclass

from .errors import ParseError

KEYWORDS = {"proc", "var", "if", "else", "while", "return", "ref", "true", "false"}

_TOKEN_RE = re.compile(
    r"""
      (?P<ws>[ \t\r]+)
    | (?P<nl>\n)
    | (?P<comment>//[^\n]*)
    | (?P<num>\d+)
    | (?P<id>[A-Za-z_][A-Za-z_0-9]*)
    | (?P<op>:=|==|!=|<=|>=|&&|\|\||[-+*/%<>!(){},;])
    """,
    re.VERBOSE,
)


@dataclass
class Token:
    kind: str  # 'num' | 'id' | 'kw' | 'op' | 'eof'
    text: str
    line: int


def tokenize(src: str):
    tokens = []
    pos, line = 0, 1
    while pos < len(src):
        m = _TOKEN_RE.match(src, pos)
        if not m:
            raise ParseError(f"unexpected character {src[pos]!r}", line)
        kind = m.lastgroup
        text = m.group()
        if kind == "nl":
            line += 1
        elif kind in ("ws", "comment"):
            pass
        elif kind == "id":
            tokens.append(Token("kw" if text in KEYWORDS else "id", text, line))
        else:
            tokens.append(Token(kind, text, line))
        pos = m.end()
    tokens.append(Token("eof", "", line))
    return tokens
