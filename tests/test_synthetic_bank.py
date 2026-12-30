"""The sample's gaps are deliberate. Each one below is written by hand from its evidence file."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from exam_readiness.assess import assess
from exam_readiness.inventory import load_inventory

SAMPLE = Path(__file__).parent.parent / "examples" / "synthetic-bank" / "inventory.yaml"


@pytest.fixture(scope="module")
def results():
    return assess(load_inventory(SAMPLE), dt.date(2026, 12, 30)).systems


def gaps(result) -> dict[str, str]:
    return {
        item.kind: item.status
        for component in result.components
        for item in component.items
        if item.status in ("failed", "missing", "stale", "thin")
    }


def test_order_tier_and_comparison(results):
    assert [(r.system.id, r.tier.tier, r.comparison, r.needs_attention) for r in results] == [
        ("fraud-hold-agent", 1, "agree", True),
        ("collections-outreach-agent", None, "bank_less_strict", True),
        ("payment-release-agent", 1, "bank_less_strict", True),
        ("customer-email-agent", 2, "agree", True),
        ("credit-memo-summarizer", 3, "agree", False),
        ("writing-assistant", 4, "agree", False),
    ]


def test_gaps(results):
    found = {r.system.id: gaps(r) for r in results}
    assert found["fraud-hold-agent"] == {
        "shutdown_test": "failed",
        "decision_rebuild": "failed",
    }
    assert found["collections-outreach-agent"] == {
        "shutdown_test": "missing",
        "fallback_test": "missing",
        "security_test": "thin",
        "monitoring_review": "missing",
        "adversarial_test": "missing",
        "decision_rebuild": "missing",
        "internal_audit": "missing",
    }
    assert found["payment-release-agent"] == {
        "oversight_review": "stale",
        "validation": "stale",
        "compliance_review": "stale",
        "shutdown_test": "stale",
        "fallback_test": "stale",
        "security_test": "stale",
        "monitoring_review": "stale",
        "adversarial_test": "stale",
        "decision_rebuild": "stale",
        "internal_audit": "missing",
    }
    assert found["customer-email-agent"] == {
        "validation": "stale",
        "privacy_review": "failed",
        "fallback_test": "missing",
    }
    assert found["credit-memo-summarizer"] == {}
    assert found["writing-assistant"] == {}
