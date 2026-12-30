"""Command line. The only place that reads the clock or prints."""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from . import __version__
from .errors import InputError
from .inventory import load_inventory

EXIT_OK = 0
EXIT_INPUT = 2
MAX_SHOWN = 50


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exam-readiness",
        description="Check a bank's AI systems for exam readiness against OCC Bulletin 2026-54.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="check the inventory's format only")
    validate.add_argument("inventory", type=Path)
    return parser


def _validate(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    print(f"Valid: {inventory.institution}, {len(inventory.systems)} systems")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    args = _parser().parse_args(argv)
    try:
        return _validate(args)
    except InputError as error:
        for problem in error.problems[:MAX_SHOWN]:
            print(problem, file=sys.stderr)
        if len(error.problems) > MAX_SHOWN:
            print(f"and {len(error.problems) - MAX_SHOWN} more problems", file=sys.stderr)
        return EXIT_INPUT


if __name__ == "__main__":
    sys.exit(main())
