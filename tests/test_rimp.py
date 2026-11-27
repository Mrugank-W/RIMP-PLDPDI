import math
import os
import unittest

from rimp import (ParseError, RunError, StaticError, check, parse, run_file,
                  run_source)
from rimp import syntax as S

EX = os.path.join(os.path.dirname(__file__), "..", "examples")


def ex(name, *inputs):
    return run_file(os.path.join(EX, name), inputs)


def run(src, *inputs):
    return run_source(src, inputs)


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


class RequiredPrograms(unittest.TestCase):
    """The four programs required by the assignment, against Python references."""

    def test_add(self):
        for m in range(0, 15):
            for n in range(0, 15):
                self.assertEqual(ex("add.rimp", m, n), m + n)
        self.assertEqual(ex("add.rimp", 10**12, 10**12), 2 * 10**12)

    def test_half(self):
        for n in range(0, 200):
            self.assertEqual(ex("half.rimp", n), n // 2)

    def test_factorial(self):
        for n in range(0, 40):
            self.assertEqual(ex("fact.rimp", n), math.factorial(n))

    def test_fibonacci_linear(self):
        for n in range(0, 100):
            self.assertEqual(ex("fib.rimp", n), fib(n))

    def test_fibonacci_recursive(self):
        for n in range(0, 15):
            self.assertEqual(ex("fib_rec.rimp", n), fib(n))


class DistinctiveFeature(unittest.TestCase):
    def test_gcd_with_out_parameters(self):
        for m in range(0, 30):
            for n in range(0, 30):
                self.assertEqual(ex("gcd.rimp", m, n), math.gcd(m, n))

    def test_aliasing_example(self):
        for m in range(0, 20):
            self.assertEqual(ex("alias.rimp", m), m + 11)

    def test_ref_vs_value_parameters(self):
        body = "proc inc(%s x) { x := x + 1; } proc main(n) { var v := n; inc(v); return v; }"
        self.assertEqual(run(body % "ref", 5), 6)  # caller's variable changed
        self.assertEqual(run(body % "", 5), 5)  # copy changed, caller untouched

    def test_swap(self):
        src = """
        proc swap(ref a, ref b) { var t := a; a := b; b := t; }
        proc main(m, n) { swap(m, n); return m * 1000 + n; }
        """
        self.assertEqual(run(src, 3, 7), 7003)

    def test_swap_aliased_is_identity(self):
        src = """
        proc swap(ref a, ref b) { var t := a; a := b; b := t; }
        proc main(n) { var x := n; swap(x, x); return x; }
        """
        self.assertEqual(run(src, 9), 9)

    def test_ref_through_two_calls(self):
        # a ref parameter can itself be passed on as a ref argument
        src = """
        proc inner(ref c) { c := c + 100; }
        proc outer(ref b) { inner(b); b := b + 1; }
        proc main(n) { var v := n; outer(v); return v; }
        """
        self.assertEqual(run(src, 1), 102)


class Semantics(unittest.TestCase):
    def test_monus(self):
        self.assertEqual(run("proc main(a, b) { return a - b; }", 3, 5), 0)
        self.assertEqual(run("proc main(a, b) { return a - b; }", 5, 3), 2)

    def test_div_mod(self):
        self.assertEqual(run("proc main(a, b) { return a / b; }", 17, 5), 3)
        self.assertEqual(run("proc main(a, b) { return a % b; }", 17, 5), 2)

    def test_division_by_zero_is_stuck(self):
        with self.assertRaises(RunError):
            run("proc main(a) { return a / 0; }", 1)
        with self.assertRaises(RunError):
            run("proc main(a) { return a % 0; }", 1)

    def test_fall_off_end_returns_zero(self):
        self.assertEqual(run("proc main(n) { var x := n; }", 5), 0)

    def test_return_exits_loops_and_blocks(self):
        src = """
        proc main(n) {
          var i := 0;
          while true {
            { if i == n { return i * 10; } }
            i := i + 1;
          }
        }
        """
        self.assertEqual(run(src, 4), 40)

    def test_scoping_and_shadowing(self):
        src = """
        proc main(n) {
          var x := 1;
          { var x := 2; x := x + 10; }   // inner x, discarded at '}'
          return x;
        }
        """
        self.assertEqual(run(src, 0), 1)

    def test_inner_assignment_to_outer_variable(self):
        src = """
        proc main(n) {
          var x := 1;
          { x := 5; }                    // no 'var': updates the outer x
          return x;
        }
        """
        self.assertEqual(run(src, 0), 5)

    def test_decl_initialiser_sees_outer_binding(self):
        src = "proc main(n) { var x := 1; { var x := x + 1; return x; } }"
        self.assertEqual(run(src, 0), 2)

    def test_call_by_value_does_not_leak(self):
        src = """
        proc f(x) { x := x + 1; return x; }
        proc main(n) { var v := n; var w := f(v); return v * 100 + w; }
        """
        self.assertEqual(run(src, 4), 4 * 100 + 5)

    def test_recursion_has_independent_locals(self):
        src = """
        proc f(n) {
          var local := n;
          if n > 0 { var ignore := f(n - 1); }
          return local;
        }
        proc main(n) { return f(n); }
        """
        self.assertEqual(run(src, 5), 5)

    def test_mutual_recursion(self):
        src = """
        proc even(n) { if n == 0 { return 1; } return odd(n - 1); }
        proc odd(n)  { if n == 0 { return 0; } return even(n - 1); }
        proc main(n) { return even(n); }
        """
        self.assertEqual([run(src, k) for k in range(6)], [1, 0, 1, 0, 1, 0])

    def test_left_to_right_evaluation_with_side_effects(self):
        src = """
        proc tick(ref c) { c := c + 1; return c; }
        proc main(n) { var c := 0; return tick(c) * 10 + tick(c); }
        """
        self.assertEqual(run(src, 0), 1 * 10 + 2)

    def test_short_circuit_and_or(self):
        # the right operand would divide by zero if it were evaluated
        src = """
        proc main(n) {
          if n != 0 && 1 / n == 1 { return 1; }   // left false: right skipped
          if n == 0 || 1 / n == 1 { return 2; }   // left true:  right skipped
          return 3;
        }
        """
        self.assertEqual(run(src, 0), 2)

    def test_side_effect_in_condition_skipped_by_short_circuit(self):
        src = """
        proc bump(ref c) { c := c + 1; return 1; }
        proc main(n) {
          var c := 0;
          if false && bump(c) == 1 { c := 100; }
          return c;
        }
        """
        self.assertEqual(run(src, 0), 0)

    def test_deep_recursion(self):
        src = """
        proc down(n) { if n == 0 { return 0; } return 1 + down(n - 1); }
        proc main(n) { return down(n); }
        """
        self.assertEqual(run(src, 3000), 3000)

    def test_runaway_recursion_reports_error(self):
        with self.assertRaises(RunError):
            run("proc f(n) { return f(n + 1); } proc main(n) { return f(n); }", 0)

    def test_wrong_number_of_inputs(self):
        with self.assertRaises(RunError):
            run("proc main(a, b) { return a; }", 1)

    def test_negative_input_rejected(self):
        with self.assertRaises(RunError):
            run("proc main(a) { return a; }", -1)


class Parsing(unittest.TestCase):
    def test_precedence_and_associativity(self):
        self.assertEqual(run("proc main(n) { return 2 + 3 * 4; }", 0), 14)
        self.assertEqual(run("proc main(n) { return (2 + 3) * 4; }", 0), 20)
        self.assertEqual(run("proc main(n) { return 10 - 3 - 2; }", 0), 5)  # left assoc

    def test_ast_shape(self):
        p = parse("proc main(n) { return 1 + 2 * n; }")
        ret = p.procs[0].body.cmds[0]
        self.assertEqual(
            ret,
            S.Return(S.BinOp("+", S.Num(1), S.BinOp("*", S.Num(2), S.Var("n")))),
        )

    def test_parenthesised_arithmetic_in_condition(self):
        self.assertEqual(run("proc main(n) { if (n + 1) * 2 > 6 { return 1; } return 0; }", 3), 1)
        self.assertEqual(run("proc main(n) { if (n + 1) * 2 > 6 { return 1; } return 0; }", 2), 0)

    def test_parenthesised_condition(self):
        src = "proc main(n) { if (n < 2 || n > 5) && !(n == 7) { return 1; } return 0; }"
        self.assertEqual([run(src, k) for k in (0, 3, 6, 7, 9)], [1, 0, 1, 0, 1])

    def test_else_if_chain(self):
        src = """
        proc main(n) {
          if n == 0 { return 10; } else if n == 1 { return 11; } else { return 12; }
        }
        """
        self.assertEqual([run(src, k) for k in range(3)], [10, 11, 12])

    def test_comments_and_whitespace(self):
        self.assertEqual(run("// hi\nproc main(n) {\n  return n; // done\n}\n", 7), 7)

    def test_call_statement_and_expression(self):
        src = "proc f(x) { return x; } proc main(n) { f(n); return f(n) + 1; }"
        self.assertEqual(run(src, 4), 5)

    def test_syntax_errors(self):
        bad = [
            "",
            "proc main(n) { return n }",  # missing ;
            "proc main(n) { return n; ",  # unclosed block
            "proc main(n) return n;",  # missing block
            "proc main(n) { x := ; }",
            "proc main(n) { if n { return 1; } }",  # not a boolean condition
            "proc main(n) { return @; }",  # bad character
            "main(n) { return n; }",  # missing 'proc'
            "proc main(n,) { return n; }",
            "proc main(n) { 5 := n; }",
        ]
        for src in bad:
            with self.subTest(src=src):
                with self.assertRaises(ParseError):
                    parse(src)

    def test_error_reports_line_number(self):
        with self.assertRaises(ParseError) as cm:
            parse("proc main(n) {\n  return n\n}")
        self.assertEqual(cm.exception.line, 3)


class StaticChecks(unittest.TestCase):
    def rejects(self, src, fragment):
        with self.assertRaises(StaticError) as cm:
            check(parse(src))
        self.assertIn(fragment, str(cm.exception))

    def test_undeclared_variable(self):
        self.rejects("proc main(n) { return y; }", "'y' is not declared")

    def test_assign_to_undeclared(self):
        self.rejects("proc main(n) { y := 1; return n; }", "'y' is not declared")

    def test_use_after_scope_ends(self):
        self.rejects("proc main(n) { { var t := 1; } return t; }", "'t' is not declared")

    def test_use_before_declaration(self):
        self.rejects("proc main(n) { var a := b; var b := 1; return a; }", "'b' is not declared")

    def test_self_reference_in_initialiser(self):
        self.rejects("proc main(n) { var x := x; return x; }", "'x' is not declared")

    def test_redeclaration_same_scope(self):
        self.rejects("proc main(n) { var x := 1; var x := 2; return x; }", "already declared")

    def test_redeclaring_parameter(self):
        self.rejects("proc main(n) { var n := 1; return n; }", "already declared")

    def test_undefined_procedure(self):
        self.rejects("proc main(n) { return nope(n); }", "undefined procedure 'nope'")

    def test_wrong_arity(self):
        self.rejects("proc f(a, b) { return a; } proc main(n) { return f(n); }", "expects 2")

    def test_ref_argument_must_be_variable(self):
        self.rejects("proc f(ref a) { a := 1; } proc main(n) { f(n + 1); return n; }",
                     "must be a variable")
        self.rejects("proc f(ref a) { a := 1; } proc main(n) { f(3); return n; }",
                     "must be a variable")

    def test_missing_main(self):
        self.rejects("proc f(n) { return n; }", "no 'main'")

    def test_duplicate_procedure(self):
        self.rejects("proc main(n) { return n; } proc main(m) { return m; }", "more than once")

    def test_duplicate_parameter(self):
        self.rejects("proc main(n, n) { return n; }", "duplicate parameter")

    def test_main_may_not_take_ref(self):
        self.rejects("proc main(ref n) { return n; }", "'main' may not have 'ref'")

    def test_reports_every_error(self):
        with self.assertRaises(StaticError) as cm:
            check(parse("proc main(n) { return a + b; }"))
        self.assertIn("'a'", str(cm.exception))
        self.assertIn("'b'", str(cm.exception))

    def test_shadowing_in_nested_block_is_allowed(self):
        check(parse("proc main(n) { { var n := 1; } return n; }"))

    def test_all_examples_are_well_formed(self):
        for name in sorted(os.listdir(EX)):
            if name.endswith(".rimp"):
                with self.subTest(example=name):
                    with open(os.path.join(EX, name), encoding="utf-8") as f:
                        check(parse(f.read()))


if __name__ == "__main__":
    unittest.main()
