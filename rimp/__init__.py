"""RIMP: IMP with recursive procedures, local variables and `ref` parameters."""

import sys
import threading

from .errors import ParseError, RimpError, RunError, StaticError
from .parser import parse
from .check import check
from .interp import Interpreter

__all__ = [
    "parse", "check", "Interpreter", "run_source", "run_file",
    "RimpError", "ParseError", "StaticError", "RunError",
]


def run_source(src, inputs=()):
    """Parse, statically check and run a RIMP program; return its result (an int)."""
    program = parse(src)
    check(program)
    return _run_deep(lambda: Interpreter(program).run_main(list(inputs)))


def run_file(path, inputs=()):
    with open(path, encoding="utf-8") as f:
        return run_source(f.read(), inputs)


def _run_deep(thunk):
    """Run `thunk` on a thread with a big stack so deep RIMP recursion works.

    Each RIMP call uses several Python frames.  Exceeding the (generous) limit
    is reported as a RunError rather than crashing the host.
    """
    box = {}

    def target():
        try:
            box["value"] = thunk()
        except RecursionError:
            box["error"] = RunError("stack overflow: recursion too deep")
        except BaseException as exc:  # propagate any other error to the caller
            box["error"] = exc

    old_limit = sys.getrecursionlimit()
    old_stack = threading.stack_size()
    sys.setrecursionlimit(200_000)
    threading.stack_size(512 * 1024 * 1024)
    try:
        t = threading.Thread(target=target)
        t.start()
        t.join()
    finally:
        sys.setrecursionlimit(old_limit)
        threading.stack_size(old_stack)
    if "error" in box:
        raise box["error"]
    return box["value"]
