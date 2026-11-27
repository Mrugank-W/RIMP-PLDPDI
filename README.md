# RIMP

**RIMP** is IMP extended with **recursive procedures**, **block-scoped local
variables** and **`ref` (call-by-reference) parameters**. It was written for the
"Design Your Own Language" mini-project (Programming Language Principles,
Design, and Implementation 2026/27). The formal syntax and big-step operational
semantics are in the accompanying report.

* Host language: Python 3.10+ (standard library only, no dependencies)
* Implementation: lexer, recursive-descent parser, static checker, big-step interpreter

## Running a program

```
python3 -m rimp FILE [INPUT ...]
```

The `INPUT`s are natural numbers, bound in order to the parameters of the
`main` procedure. The natural number that `main` returns is printed.

```
$ python3 -m rimp examples/add.rimp 7 5
12
$ python3 -m rimp examples/fact.rimp 10
3628800
$ python3 -m rimp examples/gcd.rimp 48 18
6
```

Other options: `--check` (parse and check only) and `--ast` (print the tree).
Errors go to stderr and give a non-zero exit status.

## Tests

```
python3 -m unittest discover -s tests -v
```

## Example programs (`examples/`)

| File           | Computes                         | Notes                                    |
|----------------|----------------------------------|------------------------------------------|
| `add.rimp`     | `main(m, n) = m + n`             | built-in arithmetic                      |
| `half.rimp`    | `main(n) = floor(n / 2)`         | loop, no built-in division               |
| `fact.rimp`    | `main(n) = n!`                   | recursion                                |
| `fib.rimp`     | `main(n) = F_n` (linear time)    | helper using `ref` parameters            |
| `fib_rec.rimp` | `main(n) = F_n` (double recursion) | exponential time; keep `n` small       |
| `gcd.rimp`     | `main(m, n) = gcd(m, n)`         | **distinctive:** `ref` out-parameters    |
| `alias.rimp`   | `main(m) = m + 11`               | **distinctive:** aliasing via `ref`      |

## The language in one page

```
// A program is a list of procedures; execution starts at `main`.
proc fact(n) {                    // parameters are call-by-value by default
  if n == 0 { return 1; }
  return n * fact(n - 1);         // procedures may be recursive, and may be
}                                 //   called inside expressions

proc swap(ref a, ref b) {         // `ref` parameters alias the caller's variable
  var t := a;                     // `var` declares a block-scoped local
  a := b;
  b := t;
}

proc main(m, n) {
  swap(m, n);                     // arguments for `ref` parameters must be variables
  return fact(m) + n;
}
```

* **Values:** natural numbers only. `-` is truncated subtraction (`3 - 5 = 0`);
  `/` and `%` are floor division and remainder; `/` or `%` by zero is a run-time error.
  Numbers are arbitrary-precision Python ints, so there is no overflow.
* **Commands:** `var x := e;`, `x := e;`, `f(e, ...);`, `if b {..} else {..}`,
  `while b {..}`, `return e;`, and `{ .. }` blocks.
* **Conditions:** `true false`, `== != < <= > >=`, `!`, `&&`, `||` (the last two
  short-circuit).
* **Scope:** a `var` lasts to the end of its block; inner blocks may shadow.
  There are no global variables, so a procedure sees only its own parameters
  and locals.
* **Results:** `return e;` ends the procedure immediately with a value; falling
  off the end of a procedure returns `0`.
* **Static checks** (run before execution): undeclared variables, redeclaration
  in one scope, unknown procedures, wrong argument counts, non-variable
  arguments to `ref` parameters, duplicate definitions, missing `main`.
* **Limits:** deep recursion is supported (thousands of nested calls); runaway
  recursion is reported as a `RunError` ("stack overflow") rather than crashing.
  A non-terminating program simply does not terminate.

## Layout

```
rimp/syntax.py   abstract syntax (dataclasses)
rimp/lexer.py    tokeniser
rimp/parser.py   recursive-descent parser (grammar in the docstring)
rimp/check.py    static well-formedness checker
rimp/interp.py   big-step interpreter; each method names the rule it implements
rimp/__init__.py, __main__.py   public API and command-line interface
examples/        example programs     tests/   unit tests
```
