"""The assessment: tiers, evidence gaps and which systems need attention.

Pure functions of the inventory, its evidence and a report date. Nothing here reads a file.
"""

from __future__ import annotations

import datetime as dt
from calendar import monthrange
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace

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
from .evidence import EvidenceSet, Record
from .inventory import Freshness, Inventory, System
from .tiers import TierResult, classify, compare

# Worst first. The first four are gaps.
TEST_FAILED = "the test failed"
GAPS = ("failed", "missing", "stale", "thin")
STATUSES = (*GAPS, "ready", "not_expected", "not_applicable")


@dataclass(frozen=True)
class Item:
    """The result for one kind of evidence."""

    kind: str
    title: str
    status: str
    reasons: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    record: Record | None = None
    failures: tuple[str, ...] = ()
    expires_on: dt.date | None = None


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
    def cannot_show_shutdown(self) -> bool:
        """Held to Tier 1 with no current, complete proof that it can be stopped."""
        return self.checked_as == 1 and any(
            item.kind == "shutdown_test" and item.status in ("missing", "stale", "thin")
            for component in self.components
            for item in component.items
        )

    def due_by(self, day: dt.date) -> list[Item]:
        """Ready evidence that expires on or before `day`, soonest first."""
        items = [item for c in self.components for item in c.items]
        due = [i for i in items if i.status == "ready" and i.expires_on and i.expires_on <= day]
        return sorted(due, key=lambda item: item.expires_on or day)

    @property
    def gaps(self) -> int:
        return sum(self.count(status) for status in GAPS)

    @property
    def needs_tier_decision(self) -> bool:
        """No rule decides the tier, and the bank has not settled it or gone stricter."""
        return self.tier.tier is None and self.comparison in ("undecided", "bank_less_strict")

    @property
    def needs_attention(self) -> bool:
        unsettled = self.comparison in ("bank_less_strict", "undecided", "not_declared")
        return unsettled or self.gaps > 0


@dataclass(frozen=True)
class Assessment:
    inventory: Inventory
    evidence: EvidenceSet
    as_of: dt.date
    systems: tuple[SystemResult, ...]


@dataclass(frozen=True)
class _Finding:
    status: str
    reason: str


def add_months(day: dt.date, months: int) -> dt.date:
    """The same day `months` later, or the last day of a shorter month."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    if year > dt.MAXYEAR:
        return dt.date.max
    return dt.date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def _check(field: Field, value: object) -> _Finding | None:
    label = field.name.replace("_", " ")
    if value is None or value == ():
        return _Finding("thin", f"does not state {label}")
    match field:
        case Names(must_include=needed) if left := _left_out(needed, value):  # type: ignore[arg-type]
            return _Finding("thin", f"{label} must also cover {', '.join(left)}")
        case Confirmed(failure=failure) if value is False:
            return _Finding("failed", failure)
        case Result() if value == "fail":
            return _Finding("failed", TEST_FAILED)
        case Count(least=least) if value < least:  # type: ignore[operator]
            return _Finding("thin", f"{label} is {value}, and at least {least} is needed")
        case Count(most=most) if value > most:  # type: ignore[operator]
            return _Finding("failed", f"{label} is {value}")
    return None


_SMALL_WORDS = {"of", "the", "for", "and"}


def _same_role(one: object, other: object) -> bool:
    """True for one role written two ways, such as Head of Fraud and Fraud Head."""

    def words(text: object) -> list[str]:
        spaced = "".join(c if c.isalnum() else " " for c in str(text).casefold())
        return sorted(set(spaced.split()) - _SMALL_WORDS)

    return bool(one) and words(one) == words(other)


def _plain(text: object) -> str:
    """Letters and digits only, lower case, for comparing names people typed."""
    return "".join(c for c in str(text).casefold() if c.isalnum())


def _left_out(needed: tuple[str, ...], given: tuple[str, ...]) -> list[str]:
    have = {_plain(name) for name in given}
    return [name.replace("_", " ") for name in needed if _plain(name) not in have]


@dataclass(frozen=True)
class CrossCheck:
    """A check that needs more than one field. `finds` returns a reason, or None."""

    id: str
    kinds: tuple[str, ...]
    status: str
    summary: str
    finds: Callable[[Record, System], str | None]


def _other_tier(record: Record, system: System) -> str | None:
    assessed, declared = record.values["assessed_tier"], system.declared_tier
    if assessed and declared and assessed != declared:
        return f"assessed as Tier {assessed}, but the inventory says Tier {declared}"
    return None


def _own_approval(record: Record, system: System) -> str | None:
    same = _same_role(record.values["approved_by"], system.owner)
    return "the system's owner approved it" if same else None


def _own_test(record: Record, system: System) -> str | None:
    same = _same_role(record.performed_by, system.owner)
    return "the system's owner performed it, so it is not independent" if same else None


def _not_rebuilt(record: Record, system: System) -> str | None:
    values = record.values
    sampled, rebuilt = values["decisions_sampled"], values["decisions_rebuilt"]
    if sampled and rebuilt is not None and rebuilt < sampled:
        return f"only {rebuilt} of {sampled} decisions could be rebuilt"
    return None


def _too_many_rebuilt(record: Record, system: System) -> str | None:
    values = record.values
    sampled, rebuilt = values["decisions_sampled"], values["decisions_rebuilt"]
    if sampled and rebuilt is not None and rebuilt > sampled:
        return f"says {rebuilt} decisions were rebuilt from a sample of {sampled}"
    return None


CROSS_CHECKS = (
    CrossCheck(
        "CROSS-TIER",
        ("risk_assessment",),
        "thin",
        "The assessed tier differs from the bank's tier in the inventory",
        _other_tier,
    ),
    CrossCheck(
        "CROSS-OWNER", ("approval",), "thin", "The system's owner approved it", _own_approval
    ),
    CrossCheck(
        "CROSS-PERFORMER",
        (
            "risk_assessment",
            "validation",
            "security_test",
            "adversarial_test",
            "decision_rebuild",
            "internal_audit",
        ),
        "thin",
        "The system's owner performed work that should be independent",
        _own_test,
    ),
    CrossCheck(
        "CROSS-REBUILD",
        ("decision_rebuild",),
        "failed",
        "Fewer decisions were rebuilt than sampled",
        _not_rebuilt,
    ),
    CrossCheck(
        "CROSS-SAMPLE",
        ("decision_rebuild",),
        "thin",
        "More decisions were rebuilt than sampled, which cannot be right",
        _too_many_rebuilt,
    ),
)


def _findings(
    record: Record, needed: Evidence, system: System, months: int, as_of: dt.date
) -> list[_Finding]:
    in_house = system.factors["provenance"] == "in_house"
    found = [
        _check(field, record.values[field.name])
        for field in needed.fields
        if not (in_house and getattr(field, "vendor_only", False))
    ]
    for check in CROSS_CHECKS:
        if record.kind in check.kinds and (reason := check.finds(record, system)):
            found.append(_Finding(check.status, reason))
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


def _that_count(checked: list[tuple[Record, list[_Finding]]]) -> list:
    """The latest records, and every failure that no later complete record replaces.

    A thin record cannot clear a failure. A record with no date always counts, because
    nothing shows that it is older than the others.
    """

    def failed(found: list[_Finding]) -> bool:
        return any(f.status == "failed" for f in found)

    dated = sorted((c for c in checked if c[0].date), key=lambda c: c[0].date, reverse=True)
    counted = [c for c in checked if c[0].date is None]
    cleared_on = max((r.date for r, found in dated if not _is_thin(found)), default=dt.date.min)
    for record, found in dated:
        if record.date == dated[0][0].date or (failed(found) and record.date >= cleared_on):
            counted.append((record, found))
    return counted


def _is_thin(found: list[_Finding]) -> bool:
    return any(f.status == "thin" for f in found)


def _record_notes(needed: Evidence, record: Record, records: tuple[Record, ...]) -> tuple[str, ...]:
    """Things a reader should know that are not gaps."""
    notes = []
    for field in needed.fields:
        if isinstance(field, Names) and field.also_named and record.values[field.name]:
            left = _left_out(field.also_named, record.values[field.name])  # type: ignore[arg-type]
            if left:
                notes.append(f"does not mention {', '.join(left)}")
    shared = {r.kind for r in records if r.source and r.source == record.source} - {record.kind}
    if shared:
        count = len(shared)
        notes.append(f"same source as {count} other kind{'' if count == 1 else 's'} of record")
    return tuple(notes)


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
    late = len(matching) - len(usable)
    notes = (f"{late} dated after the report date, not counted",) if late else ()
    results = []
    counted = _that_count([(r, _findings(r, needed, system, months, as_of)) for r in usable])
    for record, found in counted:
        status = found[0].status if found else "ready"
        results.append(
            Item(
                needed.kind,
                needed.title,
                status,
                reasons=tuple(f.reason for f in found),
                notes=(*notes, *_record_notes(needed, record, records)),
                record=record,
                failures=tuple(f.reason for f in found if f.status == "failed"),
                expires_on=add_months(record.date, months) if record.date else None,
            )
        )
    worst = min(results, key=lambda item: STATUSES.index(item.status), default=None)
    # Evidence nobody asked for can only show a failure. It never opens a lesser gap.
    if worst is None or (absent != "missing" and worst.status != "failed"):
        if usable:
            notes = (f"{len(usable)} supplied, not asked for here", *notes)
        return Item(needed.kind, needed.title, absent, notes=notes)
    others = tuple(
        f"{finding.reason} ({f'record dated {record.date}' if record.date else 'undated record'})"
        for record, found in counted
        for finding in found
        if finding.status == "failed" and finding.reason not in worst.reasons
    )
    others = tuple(dict.fromkeys(others))
    return replace(worst, reasons=(*worst.reasons, *others), failures=(*worst.failures, *others))


def _absent(component: Component, system: System, tier: int) -> str:
    """What it means when a component has no evidence at all."""
    if component.vendor_only and system.factors["provenance"] == "in_house":
        return "not_applicable"
    if tier == 4 and not component.expected_at_tier_4:
        return "not_expected"
    return "missing"


def _components(
    system: System, records: tuple[Record, ...], freshness: Freshness, as_of: dt.date, tier: int
) -> tuple[ComponentResult, ...]:
    """Every component, held to one tier."""
    months = freshness.tier_1_months if tier == 1 else freshness.other_months
    results = []
    for component in COMPONENTS:
        absent = _absent(component, system, tier)
        items = tuple(
            _item(needed, records, system, months, as_of, absent) for needed in component.evidence
        )
        worst = min((item.status for item in items), key=STATUSES.index)
        results.append(
            ComponentResult(
                component.id,
                component.name,
                component.pillars,
                worst,
                items,
                component.not_assessed,
            )
        )
    return tuple(results)


def _system(
    system: System, records: tuple[Record, ...], freshness: Freshness, as_of: dt.date
) -> SystemResult:
    tier = classify(system.factors)
    comparison = compare(system.declared_tier, tier)
    if comparison == "undecided" and system.declared_tier:
        # The decision is judged by the time limit of the tier it chose.
        components = _components(system, records, freshness, as_of, system.declared_tier)
        if _tier_is_settled(components):
            return SystemResult(system, tier, "settled_by_bank", system.declared_tier, components)
    checked_as = min(tier.strictest, system.declared_tier or tier.strictest)
    components = _components(system, records, freshness, as_of, checked_as)
    return SystemResult(system, tier, comparison, checked_as, components)


def _tier_is_settled(components: tuple[ComponentResult, ...]) -> bool:
    """A complete, current risk assessment that agrees with the bank's tier is the decision."""
    return any(
        item.kind == "risk_assessment" and item.status == "ready"
        for component in components
        for item in component.items
    )


def _worst_first(result: SystemResult) -> tuple:
    """Failures, conflicts and untested Tier 1 shutdowns, then tier, then gap counts."""
    gaps = Counter({status: result.count(status) for status in GAPS})
    serious = (
        gaps["failed"] > 0 or result.comparison == "bank_less_strict" or result.cannot_show_shutdown
    )
    return (
        not result.needs_attention,
        not serious,
        result.checked_as,
        *(-gaps[status] for status in GAPS),
        result.system.id,
    )


def assess(inventory: Inventory, evidence: EvidenceSet, as_of: dt.date) -> Assessment:
    """Assess every system as of a date. Raises InputError listing every problem."""
    problems = [
        Problem(f"systems[{index}].last_material_change", f"is after the report date {as_of}")
        for index, system in enumerate(inventory.systems)
        if system.last_material_change > as_of
    ]
    if problems:
        raise InputError(problems)
    results = [
        _system(system, evidence.records[system.id], inventory.freshness, as_of)
        for system in inventory.systems
    ]
    return Assessment(inventory, evidence, as_of, tuple(sorted(results, key=_worst_first)))
