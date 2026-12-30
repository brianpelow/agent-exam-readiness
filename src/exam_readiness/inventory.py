"""The inventory: which AI systems a bank runs, and seven risk factors for each."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import InputError, Problem
from .fields import Fields
from .yamlio import read_yaml

FORMAT = 1
KINDS = ("agent", "generative")

# The seven factors named in section 3.1 of the OCC framework. The values are
# this project's own scale, riskiest first.
FACTORS: dict[str, tuple[str, ...]] = {
    "decision_consequence": (
        "direct_action",
        "high_weight_decision_support",
        "decision_support",
        "information_only",
    ),
    "reversibility": ("irreversible", "partly_reversible", "reversible"),
    "impact": ("high", "moderate", "low"),
    "autonomy": (
        "autonomous",
        "partly_autonomous",
        "human_on_the_loop",
        "human_in_the_loop",
        "human_controlled",
    ),
    "data_sensitivity": ("customer_or_financial", "confidential", "limited", "none"),
    "explainability": ("not_traceable", "partly_traceable", "traceable"),
    "provenance": ("vendor_service", "fine_tuned_third_party", "in_house"),
}

_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


@dataclass(frozen=True)
class Freshness:
    """How old evidence may be, in calendar months. Defaults are ours, not the OCC's."""

    tier_1_months: int = 6
    other_months: int = 12


@dataclass(frozen=True)
class System:
    id: str
    name: str
    kind: str
    owner: str
    purpose: str
    declared_tier: int | None
    last_material_change: dt.date
    factors: dict[str, str]
    evidence: str | None = None


@dataclass(frozen=True)
class Inventory:
    institution: str
    synthetic: bool
    freshness: Freshness
    systems: tuple[System, ...]
    folder: Path


def _freshness(top: Fields, problems: list[Problem]) -> Freshness:
    value = top.raw("freshness", required=False)
    if value is None:
        return Freshness()
    fields = Fields(value, "freshness", problems)
    default = Freshness()
    windows = Freshness(
        tier_1_months=fields.number("tier_1_months", 1, 60, default.tier_1_months) or 0,
        other_months=fields.number("other_months", 1, 60, default.other_months) or 0,
    )
    fields.finish()
    return windows


def _system(value: object, where: str, problems: list[Problem]) -> System:
    fields = Fields(value, where, problems)
    system_id = fields.text("id")
    if system_id and not _ID.fullmatch(system_id):
        fields.fail("id", "must be lower-case words joined by hyphens")
    name = fields.text("name")
    kind = fields.choice("kind", KINDS)
    owner = fields.text("owner")
    purpose = fields.text("purpose")
    declared = fields.number("declared_tier", 1, 4, required=False)
    changed = fields.date("last_material_change")
    raw_factors = fields.raw("factors")
    factors: dict[str, str] = {}
    if raw_factors is not None:
        reader = Fields(raw_factors, fields.path("factors"), problems)
        factors = {factor: reader.choice(factor, FACTORS[factor]) for factor in FACTORS}
        reader.finish()
    evidence = fields.text("evidence", required=False) or None
    fields.finish()
    return System(
        id=system_id,
        name=name,
        kind=kind,
        owner=owner,
        purpose=purpose,
        declared_tier=declared,
        last_material_change=changed or dt.date.min,
        factors=factors,
        evidence=evidence,
    )


def load_inventory(path: Path) -> Inventory:
    """Read and check an inventory. Raises InputError listing every problem."""
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise InputError([Problem(path.name, "must be a set of named fields")])
    if data.get("format") != FORMAT or isinstance(data.get("format"), bool):
        raise InputError([Problem("format", f"must be {FORMAT}")])

    problems: list[Problem] = []
    top = Fields(data, "", problems)
    top.raw("format")
    institution = top.text("institution")
    synthetic = top.flag("synthetic")
    freshness = _freshness(top, problems)
    listed = top.items("systems")
    if not problems and not listed:
        top.fail("systems", "must list at least one system")
    systems = []
    seen: set[str] = set()
    for index, value in enumerate(listed):
        item = _system(value, f"systems[{index}]", problems)
        if item.id and item.id in seen:
            problems.append(Problem(f"systems[{index}].id", f"'{item.id}' is already used"))
        seen.add(item.id)
        systems.append(item)
    top.finish()
    if problems:
        raise InputError(problems)
    return Inventory(institution, synthetic, freshness, tuple(systems), path.resolve().parent)
