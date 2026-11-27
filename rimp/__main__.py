"""Command-line interface:  python -m rimp [--check] [--ast] FILE [INPUT ...]"""

import argparse
import pprint
import sys

from . import RimpError, check, parse, run_source


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="python -m rimp",
        description="Run a RIMP program. INPUTs (natural numbers) are bound, in "
        "order, to the parameters of `main`; the value it returns is printed.",
    )
    ap.add_argument("file", help="RIMP source file (.rimp)")
    ap.add_argument("inputs", nargs="*", type=int, help="natural-number inputs for main")
    ap.add_argument("--check", action="store_true", help="only parse and check; do not run")
    ap.add_argument("--ast", action="store_true", help="print the abstract syntax tree and exit")
    args = ap.parse_args(argv)

    try:
        with open(args.file, encoding="utf-8") as f:
            src = f.read()
        if args.ast:
            pprint.pprint(parse(src), width=100)
            return 0
        if args.check:
            check(parse(src))
            print("ok")
            return 0
        print(run_source(src, args.inputs))
        return 0
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except RimpError as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
