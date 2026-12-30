"""Evidence records: short, typed statements that point at a source document.

A record with the wrong shape is an input error. A record with a field left out
loads, and the assessment reports it as thin.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from .components import COUNT_LIMIT, EVIDENCE, Confirmed, Count, Field, Names, Result, Text, Tier
from .errors import InputError, Problem
from .fields import Fields
from .inventory import Inventory, System
from .yamlio import read_yaml

_LINK = re.compile(r"https://[A-Za-z0-9][A-Za-z0-9.:-]*([/?#]\S*)?")
_PEEK = 1_000_000


@dataclass(frozen=True)
class Record:
    kind: str
    date: dt.date | None
    performed_by: str
    source: str
    source_found: bool
    values: dict[str, object]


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


def _load(
    system: System, where: str, inventory: Inventory, problems: list[Problem]
) -> tuple[Record, ...]:
    if system.evidence is None:
        return ()
    folder = inventory.folder
    path = _inside(folder, system.evidence)
    if path is None:
        message = "must be a path inside the inventory folder"
        problems.append(Problem(f"{where}.evidence", message))
        return ()
    try:
        data = read_yaml(path, system.evidence)
    except InputError as error:
        problems.extend(error.problems)
        return ()
    if not isinstance(data, dict):
        problems.append(Problem(system.evidence, "must hold a list called records"))
        return ()
    top = Fields(data, "", found := [])
    records = [
        _record(value, f"records[{index}]", folder, frozenset({path, inventory.path}), found)
        for index, value in enumerate(top.items("records"))
    ]
    top.finish()
    problems.extend(Problem(f"{system.evidence} {p.where}", p.message) for p in found)
    return tuple(record for record in records if record is not None)


def load_evidence(inventory: Inventory) -> dict[str, tuple[Record, ...]]:
    """Every system's records by system id. Raises InputError listing every problem."""
    problems: list[Problem] = []
    loaded = {
        system.id: _load(system, f"systems[{index}]", inventory, problems)
        for index, system in enumerate(inventory.systems)
    }
    if problems:
        raise InputError(problems)
    return loaded


def input_files(inventory: Inventory) -> list[Path]:
    """Every local file the inventory depends on, sources included."""
    files = [inventory.path]
    for system in inventory.systems:
        if system.evidence:
            files.append(inventory.folder / system.evidence)
    for records in load_evidence(inventory).values():
        files += [
            inventory.folder / record.source
            for record in records
            if record.source and not _LINK.fullmatch(record.source)
        ]
    return files
