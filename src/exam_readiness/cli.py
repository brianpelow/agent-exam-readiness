"""Command line. The only place that reads the clock, prints or writes files."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import os
import sys
from pathlib import Path

from . import __version__
from .assess import Assessment, assess
from .errors import InputError, Problem
from .evidence import input_files, load_evidence
from .fields import parse_date
from .inventory import load_inventory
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
    names = [name.strip() for name in text.split(",")]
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
    validate = commands.add_parser(
        "validate", help="check the format of the inventory and its evidence files"
    )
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
        action="extend",
        default=[],
        metavar="LIST",
        help=f"exit 1 when any of these is found: {', '.join(GATES)}. Off by default",
    )
    check.set_defaults(run=_check)
    return parser


def _say(line: str) -> None:
    """Print one line. Losing the output never changes the result or the exit code."""
    if sys.stdout is None:
        return
    try:
        print(line, flush=True)
    except OSError as error:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        if not isinstance(error, BrokenPipeError):
            print(f"output could not be printed: {error.strerror}", file=sys.stderr)


def _validate(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    load_evidence(inventory)
    _say(f"Valid: {inventory.institution}, {len(inventory.systems)} systems")
    return EXIT_OK


def _same_file(one: Path, other: Path) -> bool:
    """True for one file under two names, including links and letter case."""
    try:
        return one.resolve() == other.resolve() or one.samefile(other)
    except (OSError, RuntimeError):
        return False


def _draft(target: Path) -> Path:
    """Where a report is written before it replaces the old one."""
    return target.with_name(f".{target.name}.draft")


def _write_all(reports: list[tuple[Path, str]], inputs: list[Path]) -> None:
    """Write every report or none. Never replaces an input or another report."""
    taken = list(inputs)
    for target, _ in reports:
        if target.is_dir():
            raise InputError([Problem(str(target), "cannot be written")])
        used = any(_same_file(name, other) for name in (target, _draft(target)) for other in taken)
        if used:
            raise InputError([Problem(str(target), "is already used, so it is not overwritten")])
        taken.append(target)
    drafts = [_draft(target) for target, _ in reports]
    try:
        for draft, (target, text) in zip(drafts, reports, strict=True):
            target.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text(text, encoding="ascii", newline="\n")
        for draft, (target, _) in zip(drafts, reports, strict=True):
            draft.replace(target)
    except OSError as error:
        for draft in drafts:
            with contextlib.suppress(OSError):
                draft.unlink()
        raise InputError([Problem(str(target), "cannot be written")]) from error


def _print_summary(assessment: Assessment) -> None:
    institution = assessment.inventory.institution
    _say(f"{institution}, as of {assessment.as_of}: {headline(assessment)}")
    for result in assessment.systems:
        if result.needs_attention:
            _say(f"  {result.system.id}: {gap_counts(result)}. {tier_sentence(result)}")


def _check(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    assessment = assess(inventory, args.as_of or dt.date.today())
    outputs = ((args.html, render_html), (args.json, render_json))
    reports = [(target, render(assessment)) for target, render in outputs if target]
    if reports:
        _write_all(reports, input_files(inventory))
    _print_summary(assessment)
    counts = summary(assessment)
    tripped = [name for name in dict.fromkeys(args.fail_on) if counts[GATES[name]]]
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
