"""Abstract syntax of RIMP (matches the grammar in the report, Section 3).

Every node is a plain dataclass.  `line` fields are only used for error
messages and are excluded from equality so tests can compare trees.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Union


def _line():
    return field(default=0, compare=False)


# ---------------------------------------------------------------- expressions
@dataclass
class Num:
    value: int


@dataclass
class Var:
    name: str
    line: int = _line()


@dataclass
class BinOp:
    op: str  # one of + - * / %
    left: "Expr"
    right: "Expr"


@dataclass
class Call:
    name: str
    args: List["Expr"]
    line: int = _line()


Expr = Union[Num, Var, BinOp, Call]


# ------------------------------------------------------- boolean expressions
@dataclass
class BoolLit:
    value: bool


@dataclass
class Cmp:
    op: str  # one of == != < <= > >=
    left: Expr
    right: Expr


@dataclass
class Not:
    operand: "BExpr"


@dataclass
class And:
    left: "BExpr"
    right: "BExpr"


@dataclass
class Or:
    left: "BExpr"
    right: "BExpr"


BExpr = Union[BoolLit, Cmp, Not, And, Or]


# ------------------------------------------------------------------ commands
@dataclass
class Decl:
    """var x := e;  -- allocates a fresh cell and binds x to it."""
    name: str
    init: Expr
    line: int = _line()


@dataclass
class Assign:
    name: str
    value: Expr
    line: int = _line()


@dataclass
class If:
    cond: BExpr
    then: "Block"
    orelse: Optional["Block"]


@dataclass
class While:
    cond: BExpr
    body: "Block"


@dataclass
class Return:
    value: Expr


@dataclass
class CallStmt:
    call: Call


@dataclass
class Block:
    cmds: List["Cmd"]


Cmd = Union[Decl, Assign, If, While, Return, CallStmt, Block]


# ------------------------------------------------------------------ programs
@dataclass
class Param:
    name: str
    ref: bool = False


@dataclass
class Proc:
    name: str
    params: List[Param]
    body: Block
    line: int = _line()


@dataclass
class Program:
    procs: List[Proc]
