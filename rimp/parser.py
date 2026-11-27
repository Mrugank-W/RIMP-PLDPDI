"""Hand-written recursive-descent parser for RIMP.

Concrete grammar (EBNF; see the report for the abstract syntax):

    program := proc+
    proc    := 'proc' ID '(' [param {',' param}] ')' block
    param   := ['ref'] ID
    block   := '{' {cmd} '}'
    cmd     := 'var' ID ':=' expr ';'
             | ID ':=' expr ';'
             | ID '(' [expr {',' expr}] ')' ';'
             | 'if' bexpr block ['else' (block | ifcmd)]
             | 'while' bexpr block
             | 'return' expr ';'
             | block
    expr    := term {('+'|'-') term}
    term    := factor {('*'|'/'|'%') factor}
    factor  := NUM | ID | ID '(' [expr {',' expr}] ')' | '(' expr ')'
    bexpr   := band {'||' band}
    band    := bnot {'&&' bnot}
    bnot    := '!' bnot | batom
    batom   := 'true' | 'false' | expr relop expr | '(' bexpr ')'
    relop   := '==' | '!=' | '<' | '<=' | '>' | '>='

`//` starts a comment that runs to the end of the line.
"""

from .errors import ParseError
from .lexer import tokenize
from . import syntax as S

RELOPS = {"==", "!=", "<", "<=", ">", ">="}


class Parser:
    def __init__(self, src):
        self.toks = tokenize(src)
        self.i = 0

    # ----------------------------------------------------------- utilities
    def peek(self):
        return self.toks[self.i]

    def next(self):
        t = self.toks[self.i]
        self.i += 1
        return t

    def at(self, text):
        t = self.peek()
        return t.kind in ("op", "kw") and t.text == text

    def accept(self, text):
        if self.at(text):
            return self.next()
        return None

    def expect(self, text):
        if self.at(text):
            return self.next()
        t = self.peek()
        found = "end of input" if t.kind == "eof" else repr(t.text)
        raise ParseError(f"expected {text!r} but found {found}", t.line)

    def ident(self, what="identifier"):
        t = self.peek()
        if t.kind != "id":
            found = "end of input" if t.kind == "eof" else repr(t.text)
            raise ParseError(f"expected {what} but found {found}", t.line)
        return self.next()

    # ------------------------------------------------------------ programs
    def program(self):
        procs = []
        while self.peek().kind != "eof":
            procs.append(self.proc())
        if not procs:
            raise ParseError("empty program: expected at least one 'proc'", 1)
        return S.Program(procs)

    def proc(self):
        kw = self.expect("proc")
        name = self.ident("procedure name")
        self.expect("(")
        params = []
        if not self.at(")"):
            params.append(self.param())
            while self.accept(","):
                params.append(self.param())
        self.expect(")")
        return S.Proc(name.text, params, self.block(), kw.line)

    def param(self):
        is_ref = bool(self.accept("ref"))
        return S.Param(self.ident("parameter name").text, is_ref)

    # ------------------------------------------------------------ commands
    def block(self):
        self.expect("{")
        cmds = []
        while not self.at("}"):
            if self.peek().kind == "eof":
                raise ParseError("unclosed '{': reached end of input", self.peek().line)
            cmds.append(self.cmd())
        self.expect("}")
        return S.Block(cmds)

    def cmd(self):
        t = self.peek()
        if self.accept("var"):
            name = self.ident("variable name")
            self.expect(":=")
            e = self.expr()
            self.expect(";")
            return S.Decl(name.text, e, name.line)
        if self.at("if"):
            return self.if_cmd()
        if self.accept("while"):
            cond = self.bexpr()
            return S.While(cond, self.block())
        if self.accept("return"):
            e = self.expr()
            self.expect(";")
            return S.Return(e)
        if self.at("{"):
            return self.block()
        if t.kind == "id":
            name = self.next()
            if self.accept(":="):
                e = self.expr()
                self.expect(";")
                return S.Assign(name.text, e, name.line)
            if self.at("("):
                call = self.call_rest(name)
                self.expect(";")
                return S.CallStmt(call)
            raise ParseError(
                f"expected ':=' or '(' after {name.text!r}", self.peek().line
            )
        found = "end of input" if t.kind == "eof" else repr(t.text)
        raise ParseError(f"expected a command but found {found}", t.line)

    def if_cmd(self):
        self.expect("if")
        cond = self.bexpr()
        then = self.block()
        orelse = None
        if self.accept("else"):
            if self.at("if"):
                orelse = S.Block([self.if_cmd()])  # 'else if' sugar
            else:
                orelse = self.block()
        return S.If(cond, then, orelse)

    # --------------------------------------------------------- expressions
    def call_rest(self, name_tok):
        self.expect("(")
        args = []
        if not self.at(")"):
            args.append(self.expr())
            while self.accept(","):
                args.append(self.expr())
        self.expect(")")
        return S.Call(name_tok.text, args, name_tok.line)

    def expr(self):
        e = self.term()
        while self.at("+") or self.at("-"):
            op = self.next().text
            e = S.BinOp(op, e, self.term())
        return e

    def term(self):
        e = self.factor()
        while self.at("*") or self.at("/") or self.at("%"):
            op = self.next().text
            e = S.BinOp(op, e, self.factor())
        return e

    def factor(self):
        t = self.peek()
        if t.kind == "num":
            self.next()
            return S.Num(int(t.text))
        if t.kind == "id":
            self.next()
            if self.at("("):
                return self.call_rest(t)
            return S.Var(t.text, t.line)
        if self.accept("("):
            e = self.expr()
            self.expect(")")
            return e
        found = "end of input" if t.kind == "eof" else repr(t.text)
        raise ParseError(f"expected an expression but found {found}", t.line)

    # ------------------------------------------------- boolean expressions
    def bexpr(self):
        b = self.band()
        while self.accept("||"):
            b = S.Or(b, self.band())
        return b

    def band(self):
        b = self.bnot()
        while self.accept("&&"):
            b = S.And(b, self.bnot())
        return b

    def bnot(self):
        if self.accept("!"):
            return S.Not(self.bnot())
        return self.batom()

    def batom(self):
        if self.accept("true"):
            return S.BoolLit(True)
        if self.accept("false"):
            return S.BoolLit(False)
        if self.at("("):
            # '(' could open an arithmetic sub-expression, as in (a+b) < c,
            # or a parenthesised condition.  Try the comparison first and
            # backtrack to the parenthesised condition on failure.
            save = self.i
            try:
                return self.comparison()
            except ParseError:
                self.i = save
                self.expect("(")
                b = self.bexpr()
                self.expect(")")
                return b
        return self.comparison()

    def comparison(self):
        left = self.expr()
        t = self.peek()
        if t.kind == "op" and t.text in RELOPS:
            self.next()
            return S.Cmp(t.text, left, self.expr())
        found = "end of input" if t.kind == "eof" else repr(t.text)
        raise ParseError(
            f"expected a comparison operator (==, !=, <, <=, >, >=) but found {found}",
            t.line,
        )


def parse(src: str) -> S.Program:
    """Parse RIMP source text into a Program (raises ParseError)."""
    return Parser(src).program()
