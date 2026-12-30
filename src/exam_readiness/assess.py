"""The assessment: tiers, evidence gaps and which systems need attention.

Pure functions of the inventory, its evidence and a report date.
"""

from __future__ import annotations

import datetime as dt
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass

from .components import (
    COMPONENTS,
    Component,
    Confirmed,
    Count,
    Evidence,
    Field,
    Names,
    Result,
)
from .errors import InputError, Problem
from .evidence import Record, load_evidence
from .inventory import Freshness, Inventory, System
from .tiers import TierResult, classify, compare

# Worst first. The first four are gaps.
GAPS = ("failed", "missing", "stale", "thin")
STATUSES = (*GAPS, "ready", "not_expected", "not_applicable")


@dataclass(frozen=True)
class Item:
    """The result for one kind of evidence."""

    kind: str
    title: str
    status: str
    reasons: tuple[str, ...] = ()
    record: Record | None = None


@dataclass(frozen=True)
class ComponentResult:
    id: str
    name: str
    pillars: tuple[str, ...]
    status: str
    items: tuple[Item, ...]
    not_assessed: tuple[str, ...]


@dataclass(frozen=True)
class SystemResult:
    system: System
    tier: TierResult
    comparison: str
    checked_as: int
    components: tuple[ComponentResult, ...]

    def count(self, status: str) -> int:
        """How many evidence items have this status."""
        return sum(item.status == status for c in self.components for item in c.items)

    @property
    def gaps(self) -> int:
        return sum(self.count(status) for status in GAPS)

    @property
    def needs_attention(self) -> bool:
        unsettled = self.comparison in ("bank_less_strict", "undecided", "not_declared")
        return unsettled or self.gaps > 0


@dataclass(frozen=True)
class Assessment:
    inventory: Inventory
    as_of: dt.date
    systems: tuple[SystemResult, ...]


@dataclass(frozen=True)
class _Finding:
    status: str
    reason: str


def add_months(day: dt.date, months: int) -> dt.date:
    """The same day `months` later, or the last day of a shorter month."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return dt.date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def _check(field: Field, value: object) -> _Finding | None:
    label = field.name.replace("_", " ")
    if value is None or value == ():
        return _Finding("thin", f"does not state {label}")
    match field:
        case Names(must_include=needed) if set(needed) - set(value):  # type: ignore[arg-type]
            left = [name.replace("_", " ") for name in needed if name not in value]  # type: ignore[operator]
            return _Finding("thin", f"{label} does not cover {' or '.join(left)}")
        case Confirmed(failure=failure) if value is False:
            return _Finding("failed", failure)
        case Result() if value == "fail":
            return _Finding("failed", "the test failed")
        case Count(least=least) if value < least:  # type: ignore[operator]
            return _Finding("thin", f"{label} is {value}, and at least {least} is needed")
        case Count(most=most) if value > most:  # type: ignore[operator]
            return _Finding("failed", f"{label} is {value}")
    return None


def _cross_check(record: Record, system: System) -> _Finding | None:
    """Checks that need more than one field."""
    values = record.values
    if record.kind == "risk_assessment":
        assessed = values["assessed_tier"]
        if assessed and system.declared_tier and assessed != system.declared_tier:
            return _Finding(
                "thin",
                f"assessed as Tier {assessed}, but the inventory says Tier {system.declared_tier}",
            )
    if record.kind == "approval" and values["approved_by"] == system.owner:
        return _Finding("thin", "the system's owner approved it")
    if record.kind == "decision_rebuild":
        sampled, rebuilt = values["decisions_sampled"], values["decisions_rebuilt"]
        if sampled and rebuilt is not None and rebuilt < sampled:  # type: ignore[operator]
            return _Finding("failed", f"only {rebuilt} of {sampled} decisions could be rebuilt")
    return None


def _findings(
    record: Record, needed: Evidence, system: System, months: int, as_of: dt.date
) -> list[_Finding]:
    found = [_check(field, record.values[field.name]) for field in needed.fields]
    found.append(_cross_check(record, system))
    if record.date is None:
        found.append(_Finding("thin", "has no date"))
    else:
        if add_months(record.date, months) < as_of:
            found.append(_Finding("stale", f"dated {record.date}, over {months} months old"))
        if record.date < system.last_material_change:
            changed = system.last_material_change
            found.append(_Finding("stale", f"dated before the material change on {changed}"))
    if not record.performed_by:
        found.append(_Finding("thin", "does not say who performed it"))
    if not record.source:
        found.append(_Finding("thin", "has no source"))
    elif not record.source_found:
        found.append(_Finding("thin", "its source file is missing or empty"))
    return sorted((f for f in found if f), key=lambda f: STATUSES.index(f.status))


def _item(
    needed: Evidence,
    records: tuple[Record, ...],
    system: System,
    months: int,
    as_of: dt.date,
    absent: str,
) -> Item:
    matching = [r for r in records if r.kind == needed.kind]
    usable = [r for r in matching if r.date is None or r.date <= as_of]
    if not usable:
        ignored = len(matching)
        reasons = (f"{ignored} dated after the report date, not counted",) if ignored else ()
        return Item(needed.kind, needed.title, absent, reasons)
    latest = max((r.date for r in usable if r.date), default=None)
    results = []
    for record in (r for r in usable if r.date == latest):
        found = _findings(record, needed, system, months, as_of)
        status = found[0].status if found else "ready"
        results.append(
            Item(needed.kind, needed.title, status, tuple(f.reason for f in found), record)
        )
    return min(results, key=lambda item: STATUSES.index(item.status))


def _absent(component: Component, system: System, tier: int) -> str:
    """What it means when a component has no evidence at all."""
    if component.vendor_only and system.factors["provenance"] == "in_house":
        return "not_applicable"
    if tier == 4 and not component.expected_at_tier_4:
        return "not_expected"
    return "missing"


def _system(
    system: System, records: tuple[Record, ...], freshness: Freshness, as_of: dt.date
) -> SystemResult:
    tier = classify(system.factors)
    checked_as = min(tier.strictest, system.declared_tier or tier.strictest)
    months = freshness.tier_1_months if checked_as == 1 else freshness.other_months
    components = []
    for component in COMPONENTS:
        absent = _absent(component, system, checked_as)
        items = tuple(
            _item(needed, records, system, months, as_of, absent) for needed in component.evidence
        )
        worst = min((item.status for item in items), key=STATUSES.index)
        components.append(
            ComponentResult(
                component.id,
                component.name,
                component.pillars,
                worst,
                items,
                component.not_assessed,
            )
        )
    comparison = compare(system.declared_tier, tier)
    return SystemResult(system, tier, comparison, checked_as, tuple(components))


def _worst_first(result: SystemResult) -> tuple:
    gaps = Counter({status: result.count(status) for status in GAPS})
    return (
        not result.needs_attention,
        result.checked_as,
        *(-gaps[status] for status in GAPS),
        result.system.id,
    )


def assess(inventory: Inventory, as_of: dt.date) -> Assessment:
    """Assess every system as of a date. Raises InputError listing every problem."""
    problems = [
        Problem(f"systems[{index}].last_material_change", f"is after the report date {as_of}")
        for index, system in enumerate(inventory.systems)
        if system.last_material_change > as_of
    ]
    if problems:
        raise InputError(problems)
    evidence = load_evidence(inventory)
    results = [
        _system(system, evidence[system.id], inventory.freshness, as_of)
        for system in inventory.systems
    ]
    return Assessment(inventory, as_of, tuple(sorted(results, key=_worst_first)))
