from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from evidence_samples import FIELDS

from exam_readiness.assess import CROSS_CHECKS, STATUSES
from exam_readiness.components import COMPONENTS
from exam_readiness.inventory import Freshness
from exam_readiness.report_json import REPORT_FORMAT
from exam_readiness.tiers import RULE_SET, RULES

DOCS = Path(__file__).parent.parent / "docs"
REPORT = DOCS.parent / "examples" / "synthetic-bank" / "reports" / "report.json"


def keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*(keys(inner) for inner in value.values()))
    if isinstance(value, list):
        return set().union(*(keys(inner) for inner in value))
    return set()


VALUES = {
    *("agree", "bank_less_strict", "bank_stricter", "settled_by_bank", "null", "none"),
    "confidential",
    *("ready", "not_expected", "not_applicable"),
    *("link_not_opened", "file_present", "file_missing_or_empty"),
}


def test_every_value_the_report_can_hold_is_on_the_page():
    page = (DOCS / "report-format.md").read_text("utf-8")
    comparisons = {"agree", "bank_less_strict", "bank_stricter", "undecided", "settled_by_bank"}
    sources = {"link_not_opened", "file_present", "file_missing_or_empty", "none"}
    values = {*STATUSES, *comparisons, "not_declared", *sources, *(rule.id for rule in RULES)}
    assert {value for value in values if f"`{value}`" not in page} == set()


def test_a_rule_change_needs_a_new_rule_set():
    checks = [(c.id, c.kinds, c.status, c.summary) for c in CROSS_CHECKS]
    rules = repr((RULES, COMPONENTS, checks, Freshness())).encode()
    found = (RULE_SET, hashlib.sha256(rules).hexdigest()[:16])
    assert found == (1, "1aef6f27462f9970"), (
        "The rules changed. Raise RULE_SET, add 'Results that change' to the changelog, "
        "then update this pair (ADR 0006)."
    )


def test_the_json_page_and_the_json_report_name_the_same_fields():
    page = (DOCS / "report-format.md").read_text("utf-8")
    named = {word for word in re.findall(r"`([A-Za-z0-9_-]+)`", page)} - {"--json"}
    assert named - VALUES == keys(json.loads(REPORT.read_text("utf-8")))
    assert f"`report_format` {REPORT_FORMAT}" in page


@pytest.mark.parametrize(
    ("label", "vendor", "tier_4"),
    [
        ("Vendor, Tiers 1 to 3", True, False),
        ("Built in house, Tiers 1 to 3", False, False),
        ("Vendor, Tier 4", True, True),
        ("Built in house, Tier 4", False, True),
    ],
)
def test_the_cost_page_counts_what_a_bank_has_to_write(label, vendor, tier_4):
    page = (DOCS / "cost.md").read_text("utf-8")
    records, values = re.search(rf"\| {label} \| (\d+) \| (\d+) \|", page).groups()
    items = [
        item
        for component in COMPONENTS
        if (vendor or not component.vendor_only) and (component.expected_at_tier_4 or not tier_4)
        for item in component.evidence
    ]
    # Counted from the hand-written sample records, plus kind, date, performer and source.
    total = sum(len(FIELDS[item.kind]) + 4 for item in items)
    assert int(records) == len(items)
    assert int(values) == total - (not vendor)  # vendor_training_blocked is a vendor question


def test_adr_4_states_the_tier_4_choice_for_every_component():
    text = (DOCS / "adr" / "0004-evidence-is-a-short-structured-record.md").read_text("utf-8")
    rows = dict(re.findall(r"^\| (2\.\d+) [^|]+\| (yes|no) \|", text, re.M))
    assert rows == {c.id: "yes" if c.expected_at_tier_4 else "no" for c in COMPONENTS}


def test_rule_ids_are_unique():
    ids = [check.id for check in CROSS_CHECKS]
    assert len(ids) == len(set(ids))
