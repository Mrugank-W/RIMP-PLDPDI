"""Big-step interpreter for RIMP.

Each method corresponds to a judgment of the operational semantics in the
report (Section 4).  Correspondence:

    eval_expr(e, rho)      <e, rho, sigma>   ⇓ <n, sigma'>
    eval_bexpr(b, rho)     <b, rho, sigma>   ⇓ <t, sigma'>
    bind_args(...)         <args; params, rho, sigma> ⇓ <rho_callee, sigma'>
    exec_cmds(cs, rho)     <cs, rho, sigma>  ⇓ <rho', sigma', kappa>
    call(c, rho)           the (Call) rule

* The store sigma is a Python list `self.store` indexed by location (an int).
  Rather than passing sigma in and out of every judgment we mutate this one
  list.  Because the semantics threads sigma strictly left to right (never
  branching, never backtracking) this is equivalent.
* The environment rho is a dict from names to locations.
* The completion kappa is `None` for normal completion (the ◇ of the report)
  or an int n for `ret n`.  (An int is never confused with None.)
* `fresh(sigma)` is |dom(sigma)|, i.e. the next free index; cells are never
  freed, so this is deterministic.
* Naturals are Python ints; `-` is truncated subtraction (monus).
"""

from .errors import RunError
from . import syntax as S


class Interpreter:
    def __init__(self, program):
        self.procs = {p.name: p for p in program.procs}
        self.store = []

    # --------------------------------------------------------------- store
    def alloc(self, n):
        """alloc(sigma, n) = (l, sigma[l -> n]) with l = |dom sigma|."""
        self.store.append(n)
        return len(self.store) - 1

    # --------------------------------------------------------- expressions
    def eval_expr(self, e, rho):
        if isinstance(e, S.Num):  # (Num)
            return e.value
        if isinstance(e, S.Var):  # (Var)
            return self.store[rho[e.name]]
        if isinstance(e, S.BinOp):  # (Bin): left operand first, then right
            a = self.eval_expr(e.left, rho)
            b = self.eval_expr(e.right, rho)
            return self.binop(e.op, a, b)
        if isinstance(e, S.Call):  # (Call)
            return self.call(e, rho)
        raise AssertionError(f"unknown expression {e!r}")

    @staticmethod
    def binop(op, a, b):
        if op == "+":
            return a + b
        if op == "-":
            return max(0, a - b)  # truncated subtraction keeps results in N
        if op == "*":
            return a * b
        if op in ("/", "%"):
            if b == 0:
                raise RunError(f"division by zero in '{a} {op} 0'")
            return a // b if op == "/" else a % b
        raise AssertionError(op)

    def eval_bexpr(self, b, rho):
        if isinstance(b, S.BoolLit):
            return b.value
        if isinstance(b, S.Cmp):  # (Cmp): left operand first
            x = self.eval_expr(b.left, rho)
            y = self.eval_expr(b.right, rho)
            return {
                "==": x == y, "!=": x != y,
                "<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y,
            }[b.op]
        if isinstance(b, S.Not):
            return not self.eval_bexpr(b.operand, rho)
        if isinstance(b, S.And):  # short-circuit: (And-ff) / (And-tt)
            return self.eval_bexpr(b.left, rho) and self.eval_bexpr(b.right, rho)
        if isinstance(b, S.Or):  # short-circuit: (Or-tt) / (Or-ff)
            return self.eval_bexpr(b.left, rho) or self.eval_bexpr(b.right, rho)
        raise AssertionError(f"unknown boolean expression {b!r}")

    # ---------------------------------------------------------------- calls
    def bind_args(self, params, args, rho):
        """Build the callee environment, left to right.

        (Args-val): evaluate the argument, allocate a FRESH cell holding it.
        (Args-ref): bind the parameter to the *existing* cell of the variable,
                    so callee and caller share it (aliasing).
        """
        callee_rho = {}
        for prm, arg in zip(params, args):
            if prm.ref:
                callee_rho[prm.name] = rho[arg.name]  # arg is a Var (static check)
            else:
                callee_rho[prm.name] = self.alloc(self.eval_expr(arg, rho))
        return callee_rho

    def call(self, c, rho):
        proc = self.procs[c.name]
        callee_rho = self.bind_args(proc.params, c.args, rho)
        kappa = self.exec_cmds(proc.body.cmds, callee_rho)
        return 0 if kappa is None else kappa  # result(⋄) = 0, result(ret n) = n

    # ------------------------------------------------------------ commands
    def exec_cmds(self, cmds, rho):
        """Run a command sequence in a *private copy* of rho.

        Declarations extend the copy, which is discarded at the end: this is
        exactly the (Block) rule, which restores the environment on exit.
        Returns None (normal) or the returned natural number.
        """
        rho = dict(rho)
        for c in cmds:
            kappa = self.exec_cmd(c, rho)
            if kappa is not None:  # (Seq-ret): stop at the first `return`
                return kappa
        return None

    def exec_cmd(self, c, rho):
        if isinstance(c, S.Decl):  # (Decl): e is evaluated in the OLD rho
            rho[c.name] = self.alloc(self.eval_expr(c.init, rho))
            return None
        if isinstance(c, S.Assign):  # (Assign)
            self.store[rho[c.name]] = self.eval_expr(c.value, rho)
            return None
        if isinstance(c, S.If):  # (If-tt) / (If-ff)
            if self.eval_bexpr(c.cond, rho):
                return self.exec_cmds(c.then.cmds, rho)
            if c.orelse is not None:
                return self.exec_cmds(c.orelse.cmds, rho)
            return None
        if isinstance(c, S.While):  # (While-ff) / (While-tt) / (While-ret)
            while self.eval_bexpr(c.cond, rho):
                kappa = self.exec_cmds(c.body.cmds, rho)
                if kappa is not None:
                    return kappa
            return None
        if isinstance(c, S.Return):  # (Return)
            return self.eval_expr(c.value, rho)
        if isinstance(c, S.CallStmt):  # (CallStmt): result is discarded
            self.call(c.call, rho)
            return None
        if isinstance(c, S.Block):  # (Block)
            return self.exec_cmds(c.cmds, rho)
        raise AssertionError(f"unknown command {c!r}")

    # --------------------------------------------------------- whole program
    def run_main(self, inputs):
        main = self.procs["main"]
        if len(inputs) != len(main.params):
            names = ", ".join(p.name for p in main.params)
            raise RunError(
                f"'main' takes {len(main.params)} input(s) ({names}) "
                f"but {len(inputs)} were given"
            )
        for n in inputs:
            if not isinstance(n, int) or n < 0:
                raise RunError(f"inputs must be natural numbers, got {n!r}")
        rho = {p.name: self.alloc(n) for p, n in zip(main.params, inputs)}
        kappa = self.exec_cmds(main.body.cmds, rho)
        return 0 if kappa is None else kappa
