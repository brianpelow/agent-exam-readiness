"""Evidence records: short, typed statements that point at a source document.

A record with the wrong shape is an input error. A record with a field left out
loads, and the assessment reports it as thin.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from .components import COUNT_LIMIT, EVIDENCE, Confirmed, Count, Field, Names, Result, Text, Tier
from .errors import InputError, Problem
from .fields import Fields
from .inventory import FORMAT, Inventory
from .yamlio import MAX_BYTES, read_yaml

_LINK = re.compile(r"https://[A-Za-z0-9][A-Za-z0-9.:-]*([/?#]\S*)?")
_PEEK = 1_000_000
MAX_TOTAL_BYTES = 20_000_000
MAX_PROBLEMS = 1_000
STOPPED = "too much evidence or too many problems, so checking stopped here"


@dataclass(frozen=True)
class Record:
    kind: str
    date: dt.date | None
    performed_by: str
    source: str
    source_found: bool
    values: dict[str, object]

    @property
    def source_check(self) -> str:
        """What the tool did with the source."""
        if not self.source:
            return "none"
        if _LINK.fullmatch(self.source):
            return "link_not_opened"
        return "file_present" if self.source_found else "file_missing_or_empty"


@dataclass(frozen=True)
class EvidenceSet:
    """Everything read from disk for one run, so nothing downstream reads again."""

    records: dict[str, tuple[Record, ...]]
    files: tuple[Path, ...]
    digests: dict[str, str]


def _inside(folder: Path, name: str) -> Path | None:
    """`name` resolved under `folder`, or None when it leads anywhere else."""
    if Path(name).is_absolute() or PureWindowsPath(name).drive or ":" in name:
        return None
    try:
        target = (folder / name).resolve()
    except (OSError, RuntimeError):  # a loop of links, reported differently across versions
        return None
    return target if target.is_relative_to(folder) else None


def _holds_something(path: Path) -> bool:
    try:
        if not path.is_file():
            return False
        with path.open("rb") as handle:
            return bool(handle.read(_PEEK).strip())
    except OSError:
        return False


def _source(fields: Fields, folder: Path, inputs: frozenset[Path]) -> tuple[str, bool]:
    source = fields.text("source", required=False)
    if not source:
        return "", False
    if _LINK.fullmatch(source):
        return source, True
    target = _inside(folder, source)
    if target is None:
        fields.fail("source", "must be a path inside the inventory folder or an https link")
        return source, False
    if target in inputs:
        fields.fail("source", "must point at a document, not at the inventory or evidence file")
        return source, False
    return source, _holds_something(target)


def _value(fields: Fields, field: Field) -> object:
    match field:
        case Text(name):
            return fields.text(name, required=False) or None
        case Names(name):
            return fields.names(name)
        case Confirmed(name):
            return fields.optional_flag(name)
        case Result(name):
            return fields.choice(name, ("pass", "fail"), required=False) or None
        case Count(name):
            return fields.optional_number(name, 0, COUNT_LIMIT)
        case Tier(name):
            return fields.optional_number(name, 1, 4)


def _record(
    value: object, where: str, folder: Path, inputs: frozenset[Path], problems: list[Problem]
) -> Record | None:
    fields = Fields(value, where, problems)
    kind = fields.choice("kind", tuple(EVIDENCE))
    if not kind:
        return None
    date = fields.date("date", required=False)
    performed_by = fields.text("performed_by", required=False)
    source, found = _source(fields, folder, inputs)
    values = {field.name: _value(fields, field) for field in EVIDENCE[kind].fields}
    fields.finish()
    return Record(kind, date, performed_by, source, found, values)


def _records(
    data: object, path: Path, label: str, inventory: Inventory, problems: list[Problem]
) -> tuple[Record, ...]:
    if not isinstance(data, dict):
        problems.append(Problem(label, "must hold a list called records"))
        return ()
    top = Fields(data, "", found := [])
    version = top.raw("format") if "format" in data else FORMAT
    if type(version) is not int or version != FORMAT:
        problems.append(Problem(label, f"format must be {FORMAT}, or left out"))
        return ()
    inputs = frozenset({path, inventory.path})
    records = []
    for index, value in enumerate(top.items("records")):
        if len(found) >= MAX_PROBLEMS:
            break
        records.append(_record(value, f"records[{index}]", inventory.folder, inputs, found))
    top.finish()
    problems.extend(Problem(f"{label} {p.where}", p.message) for p in found)
    return tuple(record for record in records if record is not None)


def load_evidence(inventory: Inventory) -> EvidenceSet:
    """Every system's records. A file is read once, even when systems share it.

    Raises InputError listing the problems.
    """
    problems: list[Problem] = []
    records: dict[str, tuple[Record, ...]] = {}
    files = [inventory.path]
    digests: dict[str, str] = {}
    seen: dict[Path, tuple[object, str, int]] = {}
    total = 0
    for index, system in enumerate(inventory.systems):
        records[system.id] = ()
        if system.evidence is None:
            continue
        path = _inside(inventory.folder, system.evidence)
        if path is None:
            message = "must be a path inside the inventory folder"
            problems.append(Problem(f"systems[{index}].evidence", message))
            continue
        try:
            if path not in seen:
                seen[path] = read_yaml(path, system.evidence)
        except InputError as error:
            problems.extend(error.problems)
            with contextlib.suppress(OSError):
                total += min(path.stat().st_size, MAX_BYTES)  # a refused file was read too
            if total > MAX_TOTAL_BYTES:
                problems.insert(0, Problem(system.evidence, STOPPED))
                break
            continue
        data, digest, size = seen[path]
        total += size  # a shared file counts for each system, because each one checks it
        if total > MAX_TOTAL_BYTES or len(problems) >= MAX_PROBLEMS:
            problems.insert(0, Problem(system.evidence, STOPPED))
            break
        found = _records(data, path, system.evidence, inventory, problems)
        records[system.id] = found
        digests[system.evidence] = digest
        files.append(path)
        files += [inventory.folder / r.source for r in found if r.source_check.startswith("file")]
    if problems:
        raise InputError(problems)
    return EvidenceSet(records, tuple(files), digests)
