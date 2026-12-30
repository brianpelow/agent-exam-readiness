"""Command line. The only place that reads the clock, prints or writes files."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import os
import re
import secrets
import signal
import stat
import sys
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from . import __version__
from .assess import GAPS, Assessment, SystemResult, assess
from .errors import InputError, Problem
from .evidence import load_evidence
from .fields import parse_date
from .inventory import load_inventory
from .report_html import render_html
from .report_json import render_json
from .template import blank_evidence, blank_inventory
from .wording import finding_lines, gap_counts, headline, tier_sentence

EXIT_OK = 0
EXIT_GATE = 1
EXIT_INPUT = 2
EXIT_BUG = 3
EXIT_STOPPED = 143
MAX_NAMED = 5
ISSUES = "https://github.com/brianpelow/agent-exam-readiness/issues"
MAX_SHOWN = 50

# Gate names and what each one looks for in a system.
GATES: dict[str, Callable[[SystemResult], bool]] = {
    "failed": lambda s: s.count("failed") > 0,
    "missing": lambda s: s.count("missing") > 0,
    "stale": lambda s: s.count("stale") > 0,
    "thin": lambda s: s.count("thin") > 0,
    "tier-conflict": lambda s: s.comparison == "bank_less_strict",
    "undecided": lambda s: s.needs_tier_decision,
    "not-declared": lambda s: s.system.declared_tier is None,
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
    check.add_argument(
        "--system",
        action="append",
        default=[],
        metavar="ID",
        help="apply --fail-on to this system only. Repeat for more. The report covers all",
    )
    check.set_defaults(run=_check)
    template = commands.add_parser("template", help="print a blank file to fill in")
    template.add_argument("which", choices=("inventory", "evidence"))
    template.add_argument("--out", type=Path, help="write to this new file, not the screen")
    template.set_defaults(run=_template)
    return parser


def _safe(line: str) -> str:
    """Break up `##`, which some CI systems read as a command anywhere in a line."""
    return re.sub("#(?=#)", "# ", line)


def _warn(line: str) -> None:
    """Print one line to stderr. Losing it never changes the exit code either."""
    try:
        print(_safe(line), file=sys.stderr, flush=True)
    except OSError:
        _silence(sys.stderr)


def _silence(stream: TextIO) -> None:
    """Point a stream that can no longer be written at nothing, so exit is quiet."""
    with contextlib.suppress(OSError, ValueError):
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())


def _say(line: str) -> None:
    """Print one line. Losing the output never changes the result or the exit code."""
    try:
        print(_safe(line), flush=True)
    except OSError as error:
        _silence(sys.stdout)
        if not isinstance(error, BrokenPipeError):
            _warn(f"output could not be printed: {error.strerror}")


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


def _copy_access(before: os.stat_result, draft: Path) -> None:
    """Give a draft the mode and group of the report it replaces."""
    mode = stat.S_IMODE(before.st_mode)
    if hasattr(os, "chown"):
        try:
            os.chown(draft, -1, before.st_gid)
        except OSError:  # not a member of that group, so nobody gets group access
            mode &= ~stat.S_IRWXG
    draft.chmod(mode)


def _write_draft(target: Path, text: str) -> Path:
    """Write beside the target under a new name. Refuses to follow or reuse anything there."""
    target.parent.mkdir(parents=True, exist_ok=True)
    draft = target.with_name(f".{target.name}.{secrets.token_hex(4)}.draft")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    # Readable by this user only, because a real report shows where controls are weak.
    # A report that is being replaced keeps the access it already had.
    before = target.stat() if target.exists() else None
    with os.fdopen(os.open(draft, flags, 0o600), "wb") as handle:
        try:
            handle.write(text.encode("ascii"))
            handle.flush()
            if before:
                _copy_access(before, draft)
        except BaseException:
            with contextlib.suppress(OSError):
                handle.close()
            with contextlib.suppress(OSError):
                draft.unlink()
            raise
    return draft


def _write_all(reports: list[tuple[Path, str]], inputs: Sequence[Path]) -> None:
    """Write every report or none. Never replaces an input or another report."""
    taken = list(inputs)
    for target, _ in reports:
        if not target.name or (os.path.exists(target) and not os.path.isfile(target)):
            raise InputError([Problem(str(target), "cannot be written, because it is not a file")])
        if any(_same_file(target, other) for other in taken):
            raise InputError([Problem(str(target), "is already used, so it is not overwritten")])
        taken.append(target)
    drafts: list[Path] = []
    replaced: list[tuple[Path, bytes | None]] = []
    try:
        for target, text in reports:
            drafts.append(_write_draft(target, text))
        for draft, (target, _) in zip(drafts, reports, strict=True):
            before = target.read_bytes() if target.exists() else None
            draft.replace(target)
            replaced.append((target, before))
    except BaseException as error:  # stopping half way must not leave two reports that differ
        problems = [Problem(str(target), "cannot be written, so no report changed")]
        for done, before in replaced:
            try:
                done.unlink() if before is None else done.write_bytes(before)
            except OSError:
                problems.append(Problem(str(done), "was replaced and could not be put back"))
        for draft in drafts:
            with contextlib.suppress(OSError):
                draft.unlink()
        if isinstance(error, OSError):
            raise InputError(problems) from error
        raise


def _print_summary(assessment: Assessment) -> None:
    # The count comes first, so typed-in text never starts a line that a CI system reads.
    institution = assessment.inventory.institution
    _say(f"{headline(assessment)}: {institution}, as of {assessment.as_of}")
    for result in assessment.systems:
        if result.needs_attention:
            _say(f"  {result.system.id}: {gap_counts(result)}. {tier_sentence(result)}")
        if result.system.evidence is None:
            _say(f"  {result.system.id}: the inventory names no evidence file, so all is missing")


def _named(ids: list[str]) -> str:
    more = f" and {len(ids) - MAX_NAMED} more" if len(ids) > MAX_NAMED else ""
    return f"({', '.join(ids[:MAX_NAMED])}{more})"


def _gate(assessment: Assessment, gates: list[str], only: list[str]) -> int:
    """Exit code for the named findings, in the named systems or in all of them."""
    unpaired = [name for name in ("missing", "thin") if name not in gates]
    if "failed" in gates and unpaired:
        _warn(
            "Gate: 'failed' alone passes when a failed record is deleted or blanked. "
            f"Add {' and '.join(unpaired)}."
        )
    if "tier-conflict" in gates and "not-declared" not in gates:
        _warn("Gate: 'tier-conflict' alone passes when the bank's tier is blank. Add not-declared.")
    systems = [s for s in assessment.systems if not only or s.system.id in only]
    found = []
    for gate in dict.fromkeys(gates):
        ids = [s.system.id for s in systems if GATES[gate](s)]
        if ids:
            found.append(f"{gate} {_named(ids)}")
    if found:
        _warn(f"Gate: found {', '.join(found)}")
        lines = [
            line
            for status in GAPS
            if status in gates
            for result in systems
            for line in finding_lines(result, status)
        ]
        for line in lines[:MAX_SHOWN]:
            _warn(f"  {line}")
        if len(lines) > MAX_SHOWN:
            _warn(f"  and {len(lines) - MAX_SHOWN} more")
        return EXIT_GATE
    return EXIT_OK


def _check(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    unknown = sorted(set(args.system) - {system.id for system in inventory.systems})
    if unknown:
        raise InputError([Problem("--system", f"no system called {name}") for name in unknown])
    evidence = load_evidence(inventory)
    assessment = assess(inventory, evidence, args.as_of or dt.date.today())
    outputs = ((args.html, render_html), (args.json, render_json))
    reports = [(target, render(assessment)) for target, render in outputs if target]
    _write_all(reports, evidence.files)
    _print_summary(assessment)
    return _gate(assessment, args.fail_on, args.system)


def _template(args: argparse.Namespace) -> int:
    blank = blank_inventory() if args.which == "inventory" else blank_evidence()
    if args.out:
        try:
            with args.out.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(blank)
        except FileExistsError as error:
            problem = Problem(str(args.out), "already exists, so it is not overwritten")
            raise InputError([problem]) from error
        except OSError as error:
            raise InputError([Problem(str(args.out), "cannot be written")]) from error
        return EXIT_OK
    for line in blank.splitlines():
        _say(line)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    args = _parser().parse_args(argv)
    # Stopped by a scheduler, the tool still puts back a half-replaced pair of reports.
    with contextlib.suppress(ValueError):  # only the main thread may set this
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(EXIT_STOPPED))
    try:
        return args.run(args)
    except InputError as error:
        for problem in error.problems[:MAX_SHOWN]:
            _warn(f"Problem: {problem}")
        if len(error.problems) > MAX_SHOWN:
            _warn(f"and {len(error.problems) - MAX_SHOWN} more problems")
        return EXIT_INPUT
    except Exception as error:  # a bug must not look like a finding, so it has its own code
        # Indented, so text from an input cannot start a line.
        for line in traceback.format_exc().splitlines():
            _warn(f"  {line}")
        _warn(f"Unexpected error: {error!r}. Please report it: {ISSUES}")
        return EXIT_BUG


if __name__ == "__main__":
    sys.exit(main())
