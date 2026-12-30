"""Sentences shared by the text and HTML reports."""

from __future__ import annotations

from collections.abc import Sequence

from .assess import GAPS, Assessment, SystemResult

FRAMEWORK = "OCC Bulletin 2026-54, Super Intelligence: Supervisory Framework (November 4, 2026)"
FRAMEWORK_LINK = "https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html"

LIMITS = (
    "The OCC wrote this framework for its examiners. It creates no supervisory expectations, "
    "and the OCC does not expect banks to use it to assess themselves.",
    "The tier rules, the evidence list and the time limits are this project's reading. The OCC "
    "publishes no tier formula and no evidence checklist.",
    "The tool checks what each evidence record states. It does not open links or judge whether a "
    "source document is accurate.",
    "A system with no gaps has complete, current records. That does not make it safe, and it does "
    "not predict an examiner's view.",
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


def rules_tier(result: SystemResult) -> str:
    if result.tier.tier:
        return str(result.tier.tier)
    allowed = [str(n) for n in range(result.tier.strictest, result.tier.loosest + 1)]
    return "Undecided" if len(allowed) == 4 else f"Undecided ({joined(allowed, 'or')})"


def tier_sentence(result: SystemResult) -> str:
    bank = result.system.declared_tier
    says = f"The bank rates this Tier {bank}." if bank else "The bank has not set a tier."
    tier = result.tier
    if tier.tier:
        agrees = tier.tier == bank
        return f"{says} The rules agree." if agrees else f"{says} The rules give Tier {tier.tier}."
    allowed = [str(n) for n in range(tier.strictest, tier.loosest + 1)]
    if result.comparison == "settled_by_bank":
        return f"{says} The rules cannot decide, and a current risk assessment settles it."
    if len(allowed) == 4:
        return f"{says} The rules cannot decide or narrow the tier."
    return f"{says} The rules cannot decide, but allow only Tier {joined(allowed, 'or')}."


def gap_titles(result: SystemResult) -> dict[str, list[str]]:
    """Titles of the evidence behind each kind of gap, worst first."""
    return {
        status: [
            item.title.lower()
            for c in result.components
            for item in c.items
            if item.status == status
        ]
        for status in GAPS
        if result.count(status)
    }


def gap_counts(result: SystemResult) -> str:
    counts = [f"{result.count(status)} {status}" for status in GAPS if result.count(status)]
    return ", ".join(counts) or "no evidence gaps"
