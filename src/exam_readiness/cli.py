"""Command line. The only place that reads the clock, prints or writes files."""

from __future__ import annotations

import argparse
import datetime as dt
import io
import sys
from pathlib import Path

from . import __version__
from .assess import Assessment, assess
from .errors import InputError, Problem
from .fields import parse_date
from .inventory import Inventory, load_inventory
from .report_html import render_html
from .report_json import render_json, summary
from .wording import gap_counts, headline, tier_sentence

EXIT_OK = 0
EXIT_GATE = 1
EXIT_INPUT = 2
MAX_SHOWN = 50

# Gate names and the summary count each one reads.
GATES = {
    "failed": "failed",
    "missing": "missing",
    "stale": "stale",
    "thin": "thin",
    "tier-conflict": "tier_conflicts",
    "undecided": "undecided",
    "not-declared": "not_declared",
}


def _report_date(text: str) -> dt.date:
    day = parse_date(text)
    if day is None or not 2000 <= day.year <= 2100:
        raise argparse.ArgumentTypeError("must be a date from 2000 to 2100 written YYYY-MM-DD")
    return day


def _gates(text: str) -> list[str]:
    names = text.split(",")
    for name in names:
        if name not in GATES:
            raise argparse.ArgumentTypeError(f"'{name}' is not one of {', '.join(GATES)}")
    return names


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exam-readiness",
        description="Check a bank's AI systems for exam readiness against OCC Bulletin 2026-54.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="check the inventory's format only")
    validate.add_argument("inventory", type=Path)
    validate.set_defaults(run=_validate)
    check = commands.add_parser("check", help="assess every system and write reports")
    check.add_argument("inventory", type=Path)
    check.add_argument("--as-of", type=_report_date, metavar="DATE", help="default: today")
    check.add_argument("--html", type=Path, metavar="FILE", help="write the executive report")
    check.add_argument("--json", type=Path, metavar="FILE", help="write the JSON report")
    check.add_argument(
        "--fail-on",
        type=_gates,
        default=[],
        metavar="LIST",
        help=f"exit 1 when any of these is found: {', '.join(GATES)}. Off by default",
    )
    check.set_defaults(run=_check)
    return parser


def _validate(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    print(f"Valid: {inventory.institution}, {len(inventory.systems)} systems")
    return EXIT_OK


def _protect_inputs(args: argparse.Namespace, inventory: Inventory) -> None:
    """Refuse an output path that would replace an input or the other report."""
    taken = {inventory.path}
    taken |= {
        inventory.folder.joinpath(s.evidence).resolve() for s in inventory.systems if s.evidence
    }
    for target in (args.html, args.json):
        if target is None:
            continue
        try:
            path = target.resolve()
        except (OSError, RuntimeError) as error:
            raise InputError([Problem(str(target), "cannot be written")]) from error
        if path in taken:
            raise InputError([Problem(str(target), "is already used, so it is not overwritten")])
        taken.add(path)


def _write(target: Path, text: str) -> None:
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="ascii", newline="\n")
    except OSError as error:
        raise InputError([Problem(str(target), "cannot be written")]) from error


def _print_summary(assessment: Assessment) -> None:
    institution = assessment.inventory.institution
    print(f"{institution}, as of {assessment.as_of}: {headline(assessment)}")
    for result in assessment.systems:
        if result.needs_attention:
            print(f"  {result.system.id}: {gap_counts(result)}. {tier_sentence(result)}")


def _check(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    assessment = assess(inventory, args.as_of or dt.date.today())
    _protect_inputs(args, inventory)
    if args.html:
        _write(args.html, render_html(assessment))
    if args.json:
        _write(args.json, render_json(assessment))
    _print_summary(assessment)
    counts = summary(assessment)
    tripped = [name for name in args.fail_on if counts[GATES[name]]]
    if tripped:
        print(f"Gate: found {', '.join(tripped)}", file=sys.stderr)
        return EXIT_GATE
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    args = _parser().parse_args(argv)
    try:
        return args.run(args)
    except InputError as error:
        for problem in error.problems[:MAX_SHOWN]:
            print(problem, file=sys.stderr)
        if len(error.problems) > MAX_SHOWN:
            print(f"and {len(error.problems) - MAX_SHOWN} more problems", file=sys.stderr)
        return EXIT_INPUT


if __name__ == "__main__":
    sys.exit(main())
