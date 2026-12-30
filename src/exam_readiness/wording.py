"""Sentences shared by the text and HTML reports."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

from .assess import GAPS, STATUSES, TEST_FAILED, Assessment, SystemResult
from .inventory import Freshness

FRAMEWORK = "OCC Bulletin 2026-54, Super Intelligence: Supervisory Framework (November 4, 2026)"
FRAMEWORK_LINK = "https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html"

FRAMEWORK_EDITION = "2026-11-04"
DUE_SOON_DAYS = 90

LIMITS = (
    "The OCC wrote this framework for its examiners. It sets no supervisory expectations and "
    "does not expect banks to use it. The tier rules and evidence list are this project's own.",
    "The bank typed in everything here: the seven factors, the last change date and each record. "
    "The tier is only as good as those answers. Links were not opened.",
    "Agent identity, delegation and signing are not assessed, even where Cybersecurity is Ready.",
    "No gaps means a complete, current record for everything these rules ask of that system. It "
    "does not make the system safe or predict an examiner's view.",
)

STATUS_MEANINGS = (
    (
        "failed",
        "the record shows the control did not hold",
    ),
    ("missing", "there is no record. If asked today, the bank has nothing to show"),
    ("stale", "the record is too old, or describes the system before its last material change"),
    ("thin", "the record leaves something out"),
)


def joined(words: Sequence[str], last: str = "and") -> str:
    words = list(words)
    return f" {last} ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def headline(assessment: Assessment) -> str:
    total = len(assessment.systems)
    attention = sum(system.needs_attention for system in assessment.systems)
    if total == 1:
        return f"{attention} of 1 system needs attention"
    return f"{attention} of {total} systems need attention"


def decisions(assessment: Assessment) -> str:
    """What the reader has to decide, in one short paragraph."""
    systems = assessment.systems
    questions = (
        (
            sum(s.count("failed") > 0 for s in systems),
            "whether the system with a failed control keeps running while it is fixed",
            "whether the {} systems with a failed control keep running while they are fixed",
        ),
        (
            sum(s.cannot_show_shutdown and not s.count("failed") for s in systems),
            "whether the system held to Tier 1 with no current shutdown test keeps running until "
            "it is tested",
            "whether the {} systems held to Tier 1 with no current shutdown test keep running "
            "until they are tested",
        ),
        (
            sum(s.comparison == "bank_less_strict" for s in systems),
            "which tier applies to the system the bank rates less strictly than these rules allow",
            "which tier applies to the {} systems the bank rates less strictly than these rules "
            "allow",
        ),
        (
            sum(s.comparison == "undecided" for s in systems),
            "which tier applies to the system these rules cannot place",
            "which tier applies to the {} systems these rules cannot place",
        ),
        (
            sum(s.comparison == "not_declared" for s in systems),
            "which tier the bank gives the system that has none",
            "which tier the bank gives the {} systems that have none",
        ),
    )
    yours = [one if count == 1 else many.format(count) for count, one, many in questions if count]
    gaps = any(s.count(status) for s in systems for status in ("missing", "stale", "thin"))
    said = ""
    if yours:
        verb = "decision is" if len(yours) == 1 else "decisions are"
        listed = ", ".join(yours[:-1]) + (", and " if yours[:-1] else "") + yours[-1]
        count = ("One", "Two", "Three", "Four", "Five")[len(yours) - 1]
        said = f"{count} {verb} yours: {listed}."
    if any(s.comparison in ("bank_less_strict", "undecided") for s in systems):
        said += " Until a tier is settled, evidence is checked at the stricter one."
    if gaps:
        said += " The owners named below close the " + ("other gaps" if yours else "gaps")
        said += "."
    return said.strip()


def _allowed(result: SystemResult) -> str:
    """The tiers an undecided system could be, or nothing when it could be any."""
    tiers = [str(n) for n in range(result.tier.strictest, result.tier.loosest + 1)]
    return "" if len(tiers) == 4 else joined(tiers, "or")


def rules_tier(result: SystemResult) -> str:
    if result.tier.tier:
        return str(result.tier.tier)
    allowed = _allowed(result)
    return f"Undecided ({allowed})" if allowed else "Undecided"


def tier_question(result: SystemResult) -> tuple[str, str] | None:
    """A label and a sentence when the tier itself needs attention."""
    bank, allowed = result.system.declared_tier, _allowed(result)
    if result.comparison == "bank_less_strict":
        if result.tier.tier:
            return "Tier conflict", (
                f"the bank says {bank}, these rules say {result.tier.tier}. "
                "You decide, with the system's owner"
            )
        return (
            "Tier conflict",
            f"the bank says {bank}, these rules allow only {allowed}. "
            "You decide, with the system's owner",
        )
    if result.comparison == "undecided":
        limit = f"these rules allow {allowed}" if allowed else "these rules cannot narrow it"
        return "Tier undecided", f"{limit}. You decide, with the system's owner"
    if result.comparison == "not_declared":
        return "No bank tier", f"these rules say {result.tier.tier}"
    return None


def tier_sentence(result: SystemResult) -> str:
    bank = result.system.declared_tier
    says = f"The bank rates this Tier {bank}." if bank else "The bank has not set a tier."
    tier = result.tier
    if tier.tier:
        agrees = tier.tier == bank
        return f"{says} The rules agree." if agrees else f"{says} The rules give Tier {tier.tier}."
    allowed = _allowed(result)
    if result.comparison == "settled_by_bank":
        return f"{says} The rules cannot decide, and a current risk assessment settles it."
    if not allowed:
        return f"{says} The rules cannot decide or narrow the tier."
    return f"{says} The rules cannot decide, but allow only Tier {allowed}."


def due_soon(result: SystemResult, assessment: Assessment) -> str:
    """One line on evidence about to expire, or nothing."""
    due = result.due_by(assessment.as_of + dt.timedelta(days=DUE_SOON_DAYS))
    if not due:
        return ""
    first = due[0].expires_on
    if len(due) == 1:
        return f"{due[0].title.lower()} on {first}"
    return f"{len(due)} records, the first on {first}"


def freshness_sentence(freshness: Freshness) -> str:
    who = "this project's default" if freshness == Freshness() else "set by the bank"
    return (
        f"Evidence lasts {freshness.tier_1_months} months at Tier 1 and {freshness.other_months} "
        f"months at other tiers ({who}), or until the next material change."
    )


def gap_lines(result: SystemResult) -> list[tuple[str, str, list[str]]]:
    """Status, label and evidence for each kind of gap, worst first."""
    changed = result.system.last_material_change
    lines: dict[tuple[str, str], list[str]] = {}
    items = [item for component in result.components for item in component.items]
    for item in sorted(items, key=lambda item: STATUSES.index(item.status)):
        if item.status not in GAPS:
            continue
        title = item.title.lower()
        why = [reason for reason in item.failures if reason != TEST_FAILED]
        if why:
            title = f"{title} ({'; '.join(why)})"
        label = item.status.capitalize()
        if item.status == "stale" and item.record.date < changed:
            label = f"Stale since the change on {changed}"
        lines.setdefault((item.status, label), []).append(title)
    return [(status, label, titles) for (status, label), titles in lines.items()]


def finding_lines(result: SystemResult, status: str) -> list[str]:
    """One line for each piece of evidence with this status, for a build log."""
    return [
        f"{result.system.id} {item.kind} {status}: {'; '.join(item.reasons) or 'no record'}"
        for component in result.components
        for item in component.items
        if item.status == status
    ]


def gap_counts(result: SystemResult) -> str:
    counts = [f"{result.count(status)} {status}" for status in GAPS if result.count(status)]
    return ", ".join(counts) or "no evidence gaps"
