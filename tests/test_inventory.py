from __future__ import annotations

import datetime as dt
import os

import pytest
import yaml
from conftest import inventory, system

from exam_readiness import __version__
from exam_readiness.errors import InputError
from exam_readiness.inventory import load_inventory

ONE_FORMAT = f"format: must be 1, the only format version {__version__} reads"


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


def test_changing_one_window_keeps_the_other_default(write):
    freshness = load_inventory(write(inventory(freshness={"tier_1_months": 3}))).freshness
    assert (freshness.tier_1_months, freshness.other_months) == (3, 12)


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
    assert problems(write(inventory(format=2))) == [ONE_FORMAT]


def test_a_missing_file_is_an_input_error(tmp_path):
    assert problems(tmp_path / "nope.yaml") == ["nope.yaml: is not a readable file"]


def test_an_oversized_file_is_refused(write):
    assert problems(write("#" * 2_000_001)) == ["inventory.yaml: larger than 2 MB"]


def test_bytes_that_are_not_text_are_refused(tmp_path):
    path = tmp_path / "inventory.yaml"
    path.write_bytes(b"\xff\xfe\x00")
    assert problems(path) == ["inventory.yaml: is not UTF-8 text"]


def test_deep_nesting_is_an_input_error(write):
    assert problems(write("[" * 5000 + "]" * 5000)) == ["inventory.yaml: nested too deeply"]


# The remaining tests come from the independent review of batch 1.


def as_typed(write, old: str, new: str):
    """The valid inventory as a person would type it, with one edit."""
    text = yaml.safe_dump(inventory(), sort_keys=False).replace("'2026-06-01'", "2026-06-01")
    assert text.count(old) == 1
    return write(text.replace(old, new))


def test_an_unquoted_date_loads(write):
    loaded = load_inventory(as_typed(write, "synthetic: true", "synthetic: false"))
    assert loaded.synthetic is False
    assert loaded.systems[0].last_material_change == dt.date(2026, 6, 1)


@pytest.mark.parametrize("typed", ["2026-02-30", "2026-06-01 10:00:00", "2026-6-1"])
def test_an_unquoted_bad_date_names_the_field(write, typed):
    assert problems(as_typed(write, "2026-06-01", typed)) == [
        "systems[0].last_material_change: must be a date written YYYY-MM-DD"
    ]


def test_a_merge_key_cannot_hide_a_second_tier(write):
    path = as_typed(write, "declared_tier: 3", "declared_tier: 3\n  <<: {declared_tier: 1}")
    assert len(problems(path)) == 1
    assert "merge keys are not accepted" in problems(path)[0]


@pytest.mark.parametrize(
    "value", ["!!bool abc", "!!int ''", "!!timestamp abc", "!!map [a]", "!x 1"]
)
def test_explicit_tags_are_refused_without_a_crash(write, value):
    assert "tags are not accepted" in problems(as_typed(write, "true", value))[0]


def test_a_field_name_that_is_not_text_is_refused(write):
    assert problems(write("? [a]\n: 1\n")) == [
        "inventory.yaml: line 1: field names must be plain text"
    ]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"kind": "robot"}, "systems[0].kind: must be one of agent, generative"),
        ({"declared_tier": 0}, "systems[0].declared_tier: must be a whole number from 1 to 4"),
        ({"declared_tier": 5}, "systems[0].declared_tier: must be a whole number from 1 to 4"),
        ({"owner": 7}, "systems[0].owner: must be text"),
        ({"owner": "  "}, "systems[0].owner: must be text"),
        ({"owner": "A\u200b"}, "systems[0].owner: contains characters that cannot be printed"),
        ({"owner": "\x1b[31m"}, "systems[0].owner: contains characters that cannot be printed"),
        ({"id": "memo-helper\n"}, "systems[0].id: must be lower-case words joined by hyphens"),
    ],
)
def test_a_bad_system_field_is_refused(write, change, expected):
    assert problems(write(inventory(system(**change)))) == [expected]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"synthetic": "yes"}, "synthetic: must be true or false"),
        ({"extra": 1}, "extra: unknown field"),
        ({"freshness": {"tier1": 3}}, "freshness.tier1: unknown field"),
        (
            {"freshness": {"other_months": 0}},
            "freshness.other_months: must be a whole number from 1 to 60",
        ),
        ({"format": True}, ONE_FORMAT),
        ({"format": 1.0}, ONE_FORMAT),
        ({"systems": "x"}, "systems: must be a list"),
        ({"systems": None}, "systems: required"),
        ({"systems": ["x"]}, "systems[0]: must be a set of named fields"),
    ],
)
def test_a_bad_top_level_field_is_refused(write, change, expected):
    assert problems(write(inventory(**change))) == [expected]


def test_factors_must_be_named_fields(write):
    item = system()
    item["factors"] = 3
    assert problems(write(inventory(item))) == ["systems[0].factors: must be a set of named fields"]


def test_an_unknown_factor_is_refused(write):
    assert problems(write(inventory(system(factors={"speed": "fast"})))) == [
        "systems[0].factors.speed: unknown field"
    ]


def test_an_empty_list_is_reported_beside_other_problems(write):
    assert problems(write("format: 1\nsynthetic: true\nsystems: []\n")) == [
        "institution: required",
        "systems: must list at least one system",
    ]


def test_the_evidence_file_name_is_kept(write):
    loaded = load_inventory(write(inventory(system(evidence="evidence/memo.yaml"))))
    assert loaded.systems[0].evidence == "evidence/memo.yaml"


def test_a_line_break_inside_text_becomes_a_space(write):
    loaded = load_inventory(write(inventory(institution="Example\nBank")))
    assert loaded.institution == "Example Bank"


def test_a_long_list_is_refused_before_it_is_read(write):
    path = write("format: 1\ninstitution: B\nsynthetic: true\nsystems: [" + "1," * 1001 + "]\n")
    assert problems(path) == ["systems: must list at most 1000 systems"]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_a_pipe_is_refused_instead_of_waiting_forever(tmp_path):
    path = tmp_path / "pipe"
    os.mkfifo(path)
    assert problems(path) == ["pipe: is not a readable file"]


def test_the_size_limits_themselves_are_accepted(write):
    text = "format: 1\ninstitution: B\nsynthetic: true\nsystems: [" + "1," * 1000 + "]\n"
    assert len(problems(write(text))) == 1000
    exact = "#" * (2_000_000 - 1) + "\n"
    assert problems(write(exact)) == ["inventory.yaml: must be a set of named fields"]


@pytest.mark.parametrize("value", ["2026-W01-1", "20260601"])
def test_a_date_in_another_iso_form_is_refused(write, value):
    found = problems(write(inventory(system(last_material_change=value))))
    assert found == ["systems[0].last_material_change: must be a date written YYYY-MM-DD"]


def test_a_number_is_not_an_id(write):
    found = problems(write(inventory(system(id=5))))
    assert found == ["systems[0].id: must be lower-case words joined by hyphens"]


def test_a_missing_flag_is_one_problem(write):
    data = inventory()
    del data["synthetic"]
    assert problems(write(data)) == ["synthetic: required"]
