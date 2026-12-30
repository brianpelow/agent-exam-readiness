"""The inventory: which AI systems a bank runs, and seven risk factors for each."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .errors import InputError, Problem
from .fields import Fields
from .yamlio import read_yaml

FORMAT = 1
MAX_SYSTEMS = 1000
KINDS = ("agent", "generative")

# The seven factors named in section 3.1 of the OCC framework. The values are
# this project's own scale, riskiest first, and are defined for the person filling
# in an inventory in docs/inventory-format.md.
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
    path: Path
    digest: str

    @property
    def folder(self) -> Path:
        """Evidence and source paths are relative to this folder."""
        return self.path.parent


def _freshness(top: Fields, problems: list[Problem]) -> Freshness:
    value = top.raw("freshness", required=False)
    if value is None:
        return Freshness()
    fields = Fields(value, "freshness", problems)
    given = {
        name: fields.optional_number(name, 1, 60) for name in ("tier_1_months", "other_months")
    }
    fields.finish()
    return Freshness(**{name: months for name, months in given.items() if months is not None})


def _system(value: object, where: str, problems: list[Problem]) -> System:
    fields = Fields(value, where, problems)
    system_id = fields.raw("id")
    if system_id is not None and not (isinstance(system_id, str) and _ID.fullmatch(system_id)):
        fields.fail("id", "must be lower-case words joined by hyphens")
        system_id = None
    name = fields.text("name")
    kind = fields.choice("kind", KINDS)
    owner = fields.text("owner")
    purpose = fields.text("purpose")
    declared = fields.optional_number("declared_tier", 1, 4)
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
        id=str(system_id or ""),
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
    data, digest, _ = read_yaml(path, path.name)
    if not isinstance(data, dict):
        raise InputError([Problem(path.name, "must be a set of named fields")])
    if type(data.get("format")) is not int or data["format"] != FORMAT:
        message = f"must be {FORMAT}, the only format version {__version__} reads"
        raise InputError([Problem("format", message)])

    problems: list[Problem] = []
    top = Fields(data, "", problems)
    top.raw("format")
    institution = top.text("institution")
    synthetic = top.flag("synthetic")
    freshness = _freshness(top, problems)
    listed = top.items("systems")
    if data.get("systems") == []:
        top.fail("systems", "must list at least one system")
    if len(listed) > MAX_SYSTEMS:
        raise InputError([Problem("systems", f"must list at most {MAX_SYSTEMS} systems")])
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
    return Inventory(institution, synthetic, freshness, tuple(systems), path.resolve(), digest)
