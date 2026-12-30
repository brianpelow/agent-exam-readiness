"""Blank files to fill in, built from the same tables the checks use."""

from __future__ import annotations

from .components import (
    COMPONENTS,
    Component,
    Confirmed,
    Count,
    Evidence,
    Field,
    Names,
    Result,
    Text,
    Tier,
)
from .inventory import FACTORS, FORMAT, KINDS
from .meanings import MEANINGS


def blank_inventory() -> str:
    """One system with every field, blank. It is refused until it is filled in."""
    lines = [
        "# See docs/inventory-format.md for what each value means.",
        f"format: {FORMAT}",
        "institution:",
        "synthetic: false",
        "systems:",
        "  - id:                      # lower-case words joined by hyphens",
        "    name:",
        f"    kind:                    # {' or '.join(KINDS)}",
        "    owner:                   # the role that answers for it",
        "    purpose:                 # one sentence",
        "    declared_tier:           # the bank's own tier, 1 to 4. Leave blank if none",
        "    last_material_change:    # YYYY-MM-DD",
        "    evidence:                # path to its evidence file. Leave blank if none",
        "    factors:",
    ]
    for name, values in FACTORS.items():
        lines += [f"      # {', '.join(values)}", f"      {name}:"]
    return "\n".join(lines) + "\n"


def _hint(field: Field) -> str:
    match field:
        case Text():
            kind = "text"
        case Names(must_include=needed):
            kind = f"list, must include {' and '.join(needed)}" if needed else "list"
        case Confirmed():
            kind = "true or false"
        case Result():
            kind = "pass or fail"
        case Count(least=least):
            kind = f"number, at least {least}" if least else "number"
        case Tier():
            kind = "1 to 4"
    return f"{kind}: {MEANINGS[field.name]}"


def _record(component: Component, item: Evidence) -> list[str]:
    asked = " Vendor systems only." if component.vendor_only else ""
    if not component.expected_at_tier_4:
        asked += " Not asked for at Tier 4."
    lines = [
        f"  # {component.id} {component.name}.{asked}",
        f"  - kind: {item.kind}",
        "    date:            # YYYY-MM-DD",
        "    performed_by:    # the role that did it",
        "    source:          # https link, or a file path from the inventory folder",
    ]
    for field in item.fields:
        lines += [f"    # {_hint(field)}", f"    {field.name}:"]
    return [*lines, ""]


def blank_evidence() -> str:
    """Every record, blank. It loads, and each record reads as thin until filled in."""
    lines = [
        "# Delete the records you have no evidence for. They will read as missing.",
        f"format: {FORMAT}",
        "records:",
    ]
    for component in COMPONENTS:
        for item in component.evidence:
            lines += _record(component, item)
    return "\n".join(lines).rstrip() + "\n"
