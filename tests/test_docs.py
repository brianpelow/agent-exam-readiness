from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from evidence_samples import FIELDS

from exam_readiness.assess import CROSS_CHECKS
from exam_readiness.components import COMPONENTS
from exam_readiness.report_json import REPORT_FORMAT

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
    *("ready", "not_expected", "not_applicable"),
    *("link_not_opened", "file_present", "file_missing_or_empty"),
}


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
