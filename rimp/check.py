"""Static well-formedness checker for RIMP.

The interpreter's semantics is only defined on programs accepted here.  The
checker enforces (all errors are collected and reported together):

  1. procedure names are unique, and a procedure `main` exists;
  2. `main` has no `ref` parameters (its inputs are plain numbers);
  3. parameter names within a procedure are distinct;
  4. every variable use / assignment refers to a variable in lexical scope;
  5. `var x := e;` does not redeclare x in the *same* scope (the procedure's
     parameters and the top level of its body share one scope; nested blocks
     open a new scope and may shadow outer names);
  6. every call names an existing procedure with the right number of arguments;
  7. the argument for each `ref` parameter is a plain variable (an l-value).

Together these guarantee that evaluation never hits an unbound variable,
an unknown procedure, an arity mismatch, or a non-variable `ref` argument.
Remaining run-time failures: division/modulo by zero, non-termination, and
exhausting the host stack.
"""

from .errors import StaticError
from . import syntax as S


class Checker:
    def __init__(self, program):
        self.program = program
        self.errors = []
        self.procs = {}

    def err(self, msg, line=None):
        self.errors.append((line, msg))

    def run(self):
        for p in self.program.procs:
            if p.name in self.procs:
                self.err(f"procedure {p.name!r} is defined more than once", p.line)
            else:
                self.procs[p.name] = p
        main = self.procs.get("main")
        if main is None:
            self.err("no 'main' procedure is defined")
        else:
            for prm in main.params:
                if prm.ref:
                    self.err("'main' may not have 'ref' parameters", main.line)
        for p in self.program.procs:
            self.check_proc(p)
        if self.errors:
            self.errors.sort(key=lambda e: (e[0] is None, e[0] or 0))
            msg = "\n".join(
                (f"line {l}: {m}" if l else m) for l, m in self.errors
            )
            raise StaticError(msg)

    # --------------------------------------------------------------- procs
    def check_proc(self, p):
        scope = set()
        for prm in p.params:
            if prm.name in scope:
                self.err(f"duplicate parameter {prm.name!r} in {p.name!r}", p.line)
            scope.add(prm.name)
        # Parameters and the top level of the body share ONE scope frame.
        self.check_cmds(p.body.cmds, [scope])

    # ------------------------------------------------------------ commands
    def check_cmds(self, cmds, scopes):
        for c in cmds:
            self.check_cmd(c, scopes)

    def check_block(self, b, scopes):
        self.check_cmds(b.cmds, scopes + [set()])

    def check_cmd(self, c, scopes):
        if isinstance(c, S.Decl):
            self.check_expr(c.init, scopes)  # init sees the OUTER binding
            if c.name in scopes[-1]:
                self.err(f"variable {c.name!r} is already declared in this scope", c.line)
            scopes[-1].add(c.name)
        elif isinstance(c, S.Assign):
            self.need_var(c.name, scopes, c.line)
            self.check_expr(c.value, scopes)
        elif isinstance(c, S.If):
            self.check_bexpr(c.cond, scopes)
            self.check_block(c.then, scopes)
            if c.orelse is not None:
                self.check_block(c.orelse, scopes)
        elif isinstance(c, S.While):
            self.check_bexpr(c.cond, scopes)
            self.check_block(c.body, scopes)
        elif isinstance(c, S.Return):
            self.check_expr(c.value, scopes)
        elif isinstance(c, S.CallStmt):
            self.check_expr(c.call, scopes)
        elif isinstance(c, S.Block):
            self.check_block(c, scopes)
        else:  # pragma: no cover
            raise AssertionError(f"unknown command {c!r}")

    # --------------------------------------------------------- expressions
    def need_var(self, name, scopes, line):
        if not any(name in s for s in scopes):
            self.err(f"variable {name!r} is not declared", line)

    def check_expr(self, e, scopes):
        if isinstance(e, S.Num):
            return
        if isinstance(e, S.Var):
            self.need_var(e.name, scopes, e.line)
        elif isinstance(e, S.BinOp):
            self.check_expr(e.left, scopes)
            self.check_expr(e.right, scopes)
        elif isinstance(e, S.Call):
            callee = self.procs.get(e.name)
            for a in e.args:
                self.check_expr(a, scopes)
            if callee is None:
                self.err(f"call to undefined procedure {e.name!r}", e.line)
                return
            if len(e.args) != len(callee.params):
                self.err(
                    f"{e.name!r} expects {len(callee.params)} argument(s) "
                    f"but is given {len(e.args)}",
                    e.line,
                )
                return
            for prm, a in zip(callee.params, e.args):
                if prm.ref and not isinstance(a, S.Var):
                    self.err(
                        f"argument for 'ref' parameter {prm.name!r} of "
                        f"{e.name!r} must be a variable",
                        e.line,
                    )
        else:  # pragma: no cover
            raise AssertionError(f"unknown expression {e!r}")

    def check_bexpr(self, b, scopes):
        if isinstance(b, S.BoolLit):
            return
        if isinstance(b, S.Cmp):
            self.check_expr(b.left, scopes)
            self.check_expr(b.right, scopes)
        elif isinstance(b, S.Not):
            self.check_bexpr(b.operand, scopes)
        elif isinstance(b, (S.And, S.Or)):
            self.check_bexpr(b.left, scopes)
            self.check_bexpr(b.right, scopes)
        else:  # pragma: no cover
            raise AssertionError(f"unknown boolean expression {b!r}")


def check(program):
    """Raise StaticError (listing every problem found) if `program` is ill-formed."""
    Checker(program).run()
