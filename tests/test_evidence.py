from __future__ import annotations

import os

import pytest
from conftest import inventory, system
from evidence_samples import record

from exam_readiness.errors import InputError
from exam_readiness.evidence import load_evidence
from exam_readiness.inventory import load_inventory
from exam_readiness.yamlio import read_yaml


@pytest.fixture
def load(write):
    def _load(data, evidence: str = "evidence/one.yaml"):
        write(data, "evidence/one.yaml")
        return load_evidence(load_inventory(write(inventory(system(evidence=evidence))))).records

    return _load


def problems(call, *args, **kwargs) -> list[str]:
    with pytest.raises(InputError) as caught:
        call(*args, **kwargs)
    return [str(p) for p in caught.value.problems]


def test_records_load(load):
    (loaded,) = load({"records": [record("approval")]})["memo-helper"]
    assert (loaded.kind, loaded.values["approved_by"]) == ("approval", "Model Risk Committee")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"aproved": True}, "aproved: unknown field"),
        ({"approved": "yes"}, "approved: must be true or false"),
        ({"approved_by": 4}, "approved_by: must be text"),
        ({"date": "2026-13-01"}, "date: must be a date written YYYY-MM-DD"),
        (
            {"source": "http://example.com"},
            "source: must be a path inside the inventory folder or an https link",
        ),
        (
            {"source": "../../secret.txt"},
            "source: must be a path inside the inventory folder or an https link",
        ),
        (
            {"source": "/etc/passwd"},
            "source: must be a path inside the inventory folder or an https link",
        ),
        (
            {"source": "javascript:alert(1)"},
            "source: must be a path inside the inventory folder or an https link",
        ),
    ],
)
def test_a_mistyped_record_is_refused_with_its_location(load, change, message):
    data = {"records": [record("approval", **change)]}
    assert problems(load, data) == [f"evidence/one.yaml records[0].{message}"]


@pytest.mark.parametrize(
    ("kind", "change", "message"),
    [
        ("validation", {"result": "maybe"}, "result: must be one of pass, fail"),
        (
            "validation",
            {"repeated_runs": -1},
            "repeated_runs: must be a whole number from 0 to 1000000000",
        ),
        ("data_review", {"data_sources": "Queue"}, "data_sources: must be a list"),
        ("data_review", {"data_sources": [1]}, "data_sources: must list text only"),
        (
            "risk_assessment",
            {"assessed_tier": 5},
            "assessed_tier: must be a whole number from 1 to 4",
        ),
    ],
)
def test_each_field_type_is_checked(load, kind, change, message):
    data = {"records": [record(kind, **change)]}
    assert problems(load, data) == [f"evidence/one.yaml records[0].{message}"]


def test_an_unknown_kind_is_refused(load):
    (message,) = problems(load, {"records": [{"kind": "vibes"}]})
    assert message.startswith("evidence/one.yaml records[0].kind: must be one of ")


@pytest.mark.parametrize("path", ["../outside.yaml", "/etc/passwd"])
def test_an_evidence_file_outside_the_folder_is_refused(load, path):
    assert problems(load, {"records": []}, evidence=path) == [
        "systems[0].evidence: must be a path inside the inventory folder"
    ]


def test_a_link_that_leads_outside_the_folder_is_refused(load, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.yaml"
    outside.write_text("records: []\n", encoding="utf-8")
    (tmp_path / "link.yaml").symlink_to(outside)
    assert problems(load, {"records": []}, evidence="link.yaml") == [
        "systems[0].evidence: must be a path inside the inventory folder"
    ]


def test_a_missing_evidence_file_is_refused(load):
    assert problems(load, {"records": []}, evidence="none.yaml") == [
        "none.yaml: is not a readable file"
    ]


def test_an_evidence_file_needs_records(load):
    assert problems(load, {"record": []}) == [
        "evidence/one.yaml records: required",
        "evidence/one.yaml record: unknown field",
    ]


@pytest.mark.parametrize(
    ("content", "found"), [("Signed minutes.", True), ("", False), (None, False)]
)
def test_a_local_source_must_exist_and_hold_something(load, write, content, found):
    if content is not None:
        write(content, "documents/minutes.txt")
    data = {"records": [record("approval", source="documents/minutes.txt")]}
    assert load(data)["memo-helper"][0].source_found is found


def test_a_link_is_accepted_without_being_fetched(load):
    assert load({"records": [record("approval")]})["memo-helper"][0].source_found is True


def test_a_system_without_an_evidence_file_has_no_records(write):
    assert load_evidence(load_inventory(write(inventory()))).records == {"memo-helper": ()}


@pytest.mark.parametrize("source", ["evidence/one.yaml", "inventory.yaml"])
def test_an_input_file_cannot_be_its_own_source(load, source):
    assert problems(load, {"records": [record("approval", source=source)]}) == [
        "evidence/one.yaml records[0].source: "
        "must point at a document, not at the inventory or evidence file"
    ]


def test_a_blank_source_file_holds_nothing(load, write):
    write(" \n\n", "blank.txt")
    assert (
        load({"records": [record("approval", source="blank.txt")]})["memo-helper"][0].source_found
        is False
    )


@pytest.mark.parametrize("source", ["https://", "https://?", "https://.", "https://a b"])
def test_a_link_needs_a_host(load, source):
    assert len(problems(load, {"records": [record("approval", source=source)]})) == 1


def test_a_loop_of_links_is_refused(load, tmp_path):
    (tmp_path / "loop").symlink_to(tmp_path / "loop")
    data = {"records": [record("approval", source="loop")]}
    try:
        assert load(data)["memo-helper"][0].source_found is False
    except InputError as error:
        assert len(error.problems) == 1


def test_a_broken_evidence_file_is_named_by_its_path(load):
    (message,) = problems(load, "records: [1")
    assert message.startswith("evidence/one.yaml: line 1")


def test_an_evidence_file_that_is_only_a_list_says_what_is_needed(load):
    assert problems(load, [record("approval")]) == [
        "evidence/one.yaml: must hold a list called records"
    ]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_a_named_pipe_is_not_read_as_a_source(write, tmp_path):
    os.mkfifo(tmp_path / "pipe")
    write({"records": [{"kind": "approval", "source": "pipe"}]}, "e.yaml")
    loaded = load_evidence(load_inventory(write(inventory(system(evidence="e.yaml")))))
    assert loaded.records["memo-helper"][0].source_check == "file_missing_or_empty"


def test_a_file_shared_by_two_systems_is_read_once(write, monkeypatch):
    write({"records": [record("approval")]}, "e.yaml")
    pair = [system(id=name, evidence="e.yaml") for name in ("one", "two")]
    loaded = load_inventory(write(inventory(*pair)))
    reads = []

    def counting(path, label):
        reads.append(label)
        return read_yaml(path, label)

    monkeypatch.setattr("exam_readiness.evidence.read_yaml", counting)
    evidence = load_evidence(loaded)
    assert reads == ["e.yaml"]
    assert evidence.records["one"] == evidence.records["two"] != ()


@pytest.mark.parametrize(("name", "limit"), [("MAX_TOTAL_BYTES", 100), ("MAX_PROBLEMS", 1)])
def test_checking_stops_at_the_limits(write, monkeypatch, name, limit):
    monkeypatch.setattr(f"exam_readiness.evidence.{name}", limit)
    write({"records": [{}, {}, {}, {}]}, "e.yaml")
    systems = [system(id=f"s{n}", evidence="e.yaml") for n in range(9)]
    with pytest.raises(InputError) as caught:
        load_evidence(load_inventory(write(inventory(*systems))))
    assert "checking stopped here" in str(caught.value.problems[0])
    assert len(caught.value.problems) < 36


def test_one_bad_file_stops_at_the_problem_limit(write, monkeypatch):
    monkeypatch.setattr("exam_readiness.evidence.MAX_PROBLEMS", 2)
    write({"records": [{} for _ in range(10)]}, "e.yaml")
    with pytest.raises(InputError) as caught:
        load_evidence(load_inventory(write(inventory(system(evidence="e.yaml")))))
    assert len(caught.value.problems) == 2


def test_refused_files_count_toward_the_limit(write, monkeypatch):
    monkeypatch.setattr("exam_readiness.evidence.MAX_TOTAL_BYTES", 100)
    write("- [" + "x" * 40, "bad.yaml")
    systems = [system(id=f"s{n}", evidence="bad.yaml") for n in range(9)]
    with pytest.raises(InputError) as caught:
        load_evidence(load_inventory(write(inventory(*systems))))
    assert len(caught.value.problems) == 4


@pytest.mark.parametrize(("version", "accepted"), [(1, True), (2, False), (True, False)])
def test_an_evidence_file_may_name_its_format(write, version, accepted):
    write({"format": version, "records": []}, "e.yaml")
    inventory_ = load_inventory(write(inventory(system(evidence="e.yaml"))))
    if accepted:
        assert load_evidence(inventory_).records == {"memo-helper": ()}
        return
    with pytest.raises(InputError, match="format must be 1"):
        load_evidence(inventory_)


def test_an_absolute_path_is_refused_even_inside_the_folder(write, tmp_path):
    write({"records": []}, "e.yaml")
    for name in (str(tmp_path / "e.yaml"), "\\\\server\\share\\e.yaml"):
        with pytest.raises(InputError, match="must be a path inside the inventory folder"):
            load_evidence(load_inventory(write(inventory(system(evidence=name)))))


def test_a_list_entry_that_cannot_be_printed_is_refused(write):
    write({"records": [{"kind": "data_review", "data_sources": ["a\u202eb"]}]}, "e.yaml")
    with pytest.raises(InputError, match="must list text only"):
        load_evidence(load_inventory(write(inventory(system(evidence="e.yaml")))))
