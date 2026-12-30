from __future__ import annotations

import datetime as dt

import pytest
from conftest import inventory, system

from exam_readiness.errors import InputError
from exam_readiness.inventory import load_inventory


def problems(path) -> list[str]:
    with pytest.raises(InputError) as caught:
        load_inventory(path)
    return [str(p) for p in caught.value.problems]


def test_a_valid_inventory_loads(write):
    loaded = load_inventory(write(inventory()))
    assert loaded.institution == "Example Bank"
    assert loaded.synthetic is True
    only = loaded.systems[0]
    assert (only.id, only.declared_tier) == ("memo-helper", 3)
    assert only.last_material_change == dt.date(2026, 6, 1)
    assert only.factors["autonomy"] == "human_in_the_loop"


def test_freshness_defaults_to_six_and_twelve_months(write):
    freshness = load_inventory(write(inventory())).freshness
    assert (freshness.tier_1_months, freshness.other_months) == (6, 12)


def test_a_bank_can_change_the_freshness_windows(write):
    data = inventory(freshness={"tier_1_months": 3, "other_months": 9})
    freshness = load_inventory(write(data)).freshness
    assert (freshness.tier_1_months, freshness.other_months) == (3, 9)


@pytest.mark.parametrize("months", [0, -1, 61, "six", True, 1.5])
def test_nonsense_freshness_windows_are_refused(write, months):
    found = problems(write(inventory(freshness={"tier_1_months": months})))
    assert found == ["freshness.tier_1_months: must be a whole number from 1 to 60"]


def test_the_declared_tier_may_be_left_out(write):
    item = system()
    del item["declared_tier"]
    assert load_inventory(write(inventory(item))).systems[0].declared_tier is None


def test_every_problem_is_reported_at_once_with_its_location(write):
    bad = system(id="Bad ID", declared_tier=7, factors={"autonomy": "robot"})
    del bad["owner"]
    found = problems(write(inventory(bad)))
    assert [line.split(":")[0] for line in found] == [
        "systems[0].id",
        "systems[0].owner",
        "systems[0].declared_tier",
        "systems[0].factors.autonomy",
    ]


def test_an_unknown_key_is_refused_so_a_typo_cannot_hide(write):
    assert problems(write(inventory(system(declard_tier=1)))) == [
        "systems[0].declard_tier: unknown field"
    ]


def test_a_missing_factor_is_refused(write):
    item = system()
    del item["factors"]["reversibility"]
    assert problems(write(inventory(item))) == ["systems[0].factors.reversibility: required"]


def test_duplicate_system_ids_are_refused(write):
    assert problems(write(inventory(system(), system()))) == [
        "systems[1].id: 'memo-helper' is already used"
    ]


def test_an_empty_inventory_is_refused(write):
    assert problems(write(inventory(systems=[]))) == ["systems: must list at least one system"]


@pytest.mark.parametrize("value", ["2026-02-30", "June 2026", 20260601, "2026-06-01T10:00:00"])
def test_a_date_must_be_a_plain_calendar_date(write, value):
    assert problems(write(inventory(system(last_material_change=value)))) == [
        "systems[0].last_material_change: must be a date written YYYY-MM-DD"
    ]


def test_an_unquoted_timestamp_is_not_a_date(write):
    text = "format: 1\ninstitution: B\nsynthetic: true\nsystems: 2026-06-01 10:00:00\n"
    assert problems(write(text)) == ["systems: must be a list"]


def test_a_repeated_key_is_refused_instead_of_the_last_one_winning(write):
    assert problems(write("format: 1\nformat: 1\n")) == [
        "inventory.yaml: line 2: 'format' appears twice"
    ]


def test_aliases_are_refused(write):
    assert problems(write("format: &a 1\ninstitution: *a\n")) == [
        "inventory.yaml: line 2: YAML aliases are not accepted"
    ]


@pytest.mark.parametrize("text", ["", "- 1\n", "just text", "a: [1"])
def test_something_that_is_not_an_inventory_is_refused(write, text):
    assert len(problems(write(text))) == 1


def test_an_unknown_format_version_is_refused(write):
    assert problems(write(inventory(format=2))) == ["format: must be 1"]


def test_a_missing_file_is_an_input_error(tmp_path):
    assert problems(tmp_path / "nope.yaml") == ["nope.yaml: cannot be read"]


def test_an_oversized_file_is_refused(write):
    assert problems(write("#" * 2_000_001)) == ["inventory.yaml: larger than 2 MB"]


def test_bytes_that_are_not_text_are_refused(tmp_path):
    path = tmp_path / "inventory.yaml"
    path.write_bytes(b"\xff\xfe\x00")
    assert problems(path) == ["inventory.yaml: is not UTF-8 text"]


def test_deep_nesting_is_an_input_error(write):
    assert problems(write("[" * 5000 + "]" * 5000)) == ["inventory.yaml: nested too deeply"]
