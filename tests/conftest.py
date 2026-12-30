from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
import yaml

from exam_readiness.assess import Assessment, assess
from exam_readiness.evidence import load_evidence
from exam_readiness.inventory import load_inventory


def system(**overrides: object) -> dict:
    """A valid system. Factor overrides go in `factors`, merged over the defaults."""
    factors = {
        "decision_consequence": "decision_support",
        "reversibility": "reversible",
        "impact": "low",
        "autonomy": "human_in_the_loop",
        "data_sensitivity": "limited",
        "explainability": "traceable",
        "provenance": "in_house",
    }
    factors.update(overrides.pop("factors", {}))  # type: ignore[arg-type]
    base = {
        "id": "memo-helper",
        "name": "Memo helper",
        "kind": "generative",
        "owner": "Head of Credit",
        "purpose": "Summarizes documents for credit memos.",
        "declared_tier": 3,
        "last_material_change": "2026-06-01",
        "factors": factors,
    }
    base.update(overrides)
    return base


def assess_file(path: Path, as_of: dt.date) -> Assessment:
    loaded = load_inventory(path)
    return assess(loaded, load_evidence(loaded), as_of)


def inventory(*systems: dict, **overrides: object) -> dict:
    data = {
        "format": 1,
        "institution": "Example Bank",
        "synthetic": True,
        "systems": list(systems) or [system()],
    }
    data.update(overrides)
    return data


@pytest.fixture
def write(tmp_path: Path):
    """Write a document (dict or raw text) and return its path."""

    def _write(data: object, name: str = "inventory.yaml") -> Path:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        text = data if isinstance(data, str) else yaml.safe_dump(data, sort_keys=False)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    return _write
