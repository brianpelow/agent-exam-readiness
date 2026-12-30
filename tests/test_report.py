from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import inventory, system

from exam_readiness.cli import main

SAMPLE = Path(__file__).parent.parent / "examples" / "synthetic-bank" / "inventory.yaml"
AS_OF = ["--as-of", "2026-12-30"]


class Page(HTMLParser):
    """Collects text, tags and links, and fails on unbalanced tags."""

    VOID = {"meta", "br", "hr", "link", "img", "input"}

    def __init__(self, html: str) -> None:
        super().__init__()
        self.open: list[str] = []
        self.tags: list[tuple[str, dict]] = []
        self.words: list[str] = []
        self.feed(html)
        self.close()
        assert self.open == []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in self.VOID:
            self.open.append(tag)

    def handle_endtag(self, tag):
        assert self.open.pop() == tag

    def handle_data(self, data):
        if self.open and self.open[-1] != "style":
            self.words.append(data)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.words).split())


@pytest.fixture
def sample(tmp_path):
    """The sample bank's two reports."""
    html, data = tmp_path / "report.html", tmp_path / "report.json"
    code = main(["check", str(SAMPLE), *AS_OF, "--html", str(html), "--json", str(data)])
    assert code == 0
    return html.read_text("ascii"), json.loads(data.read_text("ascii"))


def test_the_first_table_lists_systems_needing_attention_worst_first(sample):
    page = Page(sample[0])
    rows = [attrs["data-system"] for tag, attrs in page.tags if "data-system" in attrs]
    assert rows == [
        "fraud-hold-agent",
        "collections-outreach-agent",
        "payment-release-agent",
        "customer-email-agent",
    ]
    assert "4 of 6 systems need attention" in page.text


def test_both_tiers_are_shown_and_neither_is_changed(sample):
    systems = {s["id"]: s for s in sample[1]["systems"]}
    assert systems["payment-release-agent"]["bank_tier"] == 2
    assert systems["payment-release-agent"]["rules_tier"] == 1
    assert systems["payment-release-agent"]["comparison"] == "bank_less_strict"
    undecided = systems["collections-outreach-agent"]
    assert (undecided["bank_tier"], undecided["rules_tier"]) == (3, None)
    assert undecided["rules_range"] == [1, 2]
    text = Page(sample[0]).text
    assert "The bank rates this Tier 2. The rules give Tier 1." in text
    assert (
        "The bank rates this Tier 3. The rules cannot decide, but allow only Tier 1 or 2." in text
    )


def test_every_system_shows_all_sixteen_components(sample):
    page, data = Page(sample[0]), sample[1]
    for item in data["systems"]:
        assert [c["id"] for c in item["components"]] == [f"2.{n}" for n in range(1, 17)]
        shown = [a["data-component"] for _, a in page.tags if a.get("data-owner") == item["id"]]
        assert list(dict.fromkeys(shown)) == [f"2.{n}" for n in range(1, 17)]


def test_what_is_not_assessed_is_said_in_both_reports(sample):
    for item in sample[1]["systems"]:
        security = next(c for c in item["components"] if c["id"] == "2.11")
        assert security["not_assessed"] == ["agent identity", "delegation", "signing"]
    assert "Not assessed: agent identity, delegation and signing" in Page(sample[0]).text


def test_the_report_never_claims_compliance_or_a_score(sample):
    text = Page(sample[0]).text.lower()
    assert "does not expect banks to use" in text
    for claim in ("compliant", "overall score", "grade", "passed the exam"):
        assert claim not in text
    assert not {"score", "grade", "compliant"} & set(sample[1]["summary"])


def test_the_summary_counts_are_right(sample):
    # Counted by hand from the evidence files.
    assert sample[1]["summary"] == {
        "systems": 6,
        "needing_attention": 4,
        "tier_conflicts": 2,
        "undecided": 1,
        "not_declared": 0,
        "failed": 3,
        "missing": 8,
        "stale": 10,
        "thin": 1,
    }


def test_the_report_says_when_the_data_is_made_up(sample, write, tmp_path):
    assert sample[1]["synthetic"] is True
    assert "Synthetic data" in Page(sample[0]).text
    out = tmp_path / "real.html"
    path = write(inventory(system(), synthetic=False))
    main(["check", str(path), *AS_OF, "--html", str(out)])
    assert "Synthetic data" not in Page(out.read_text("ascii")).text


def test_the_page_needs_nothing_from_the_network(sample):
    page = Page(sample[0])
    assert not {"script", "link", "img", "iframe"} & {tag for tag, _ in page.tags}
    assert "url(" not in sample[0]
    policy = next(a for t, a in page.tags if a.get("http-equiv") == "Content-Security-Policy")
    assert policy["content"].startswith("default-src 'none'")


def test_hostile_text_is_shown_and_never_run(write, tmp_path):
    hostile = "<script>alert(1)</script>\"'&"
    path = write(inventory(system(name=hostile, owner=hostile), institution=hostile))
    out = tmp_path / "report.html"
    main(["check", str(path), *AS_OF, "--html", str(out)])
    page = Page(out.read_text("ascii"))
    assert "script" not in {tag for tag, _ in page.tags}
    assert hostile in page.text


def test_only_https_sources_become_links(sample):
    links = [a["href"] for tag, a in Page(sample[0]).tags if tag == "a"]
    assert links
    assert all(link.startswith(("https://", "#")) for link in links)


def test_accented_names_survive_in_ascii_files(write, tmp_path):
    path = write(inventory(institution="Banco del R\u00edo"))
    html, data = tmp_path / "r.html", tmp_path / "r.json"
    main(["check", str(path), *AS_OF, "--html", str(html), "--json", str(data)])
    assert "Banco del R\u00edo" in Page(html.read_text("ascii")).text
    assert json.loads(data.read_text("ascii"))["institution"] == "Banco del R\u00edo"


def test_the_same_input_gives_identical_bytes_in_separate_processes(tmp_path):
    outputs = []
    for seed in ("1", "2"):
        html, data = tmp_path / f"{seed}.html", tmp_path / f"{seed}.json"
        command = [sys.executable, "-m", "exam_readiness.cli", "check", str(SAMPLE), *AS_OF]
        done = subprocess.run(
            [*command, "--html", str(html), "--json", str(data)],
            env=os.environ | {"PYTHONHASHSEED": seed},
            capture_output=True,
            check=True,
        )
        text = re.sub(rb"[^\s]*\d\.(html|json)", b"", done.stdout)
        outputs.append((html.read_bytes(), data.read_bytes(), text))
    assert outputs[0] == outputs[1]


def test_a_bank_with_no_gaps_reads_that_way(write, tmp_path, capsys):
    from evidence_samples import every_record

    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    risk = next(r for r in every_record() if r["kind"] == "risk_assessment")
    write({"records": [*records, risk | {"assessed_tier": 3}]}, "e.yaml")
    out = tmp_path / "r.html"
    assert (
        main(
            ["check", str(write(inventory(system(evidence="e.yaml")))), *AS_OF, "--html", str(out)]
        )
        == 0
    )
    assert "No systems need attention" in Page(out.read_text("ascii")).text
    assert "0 of 1 system needs attention" in capsys.readouterr().out


# Command line.
def test_the_summary_is_printed_without_any_output_file(capsys):
    assert main(["check", str(SAMPLE), *AS_OF]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "Example Bank (synthetic), as of 2026-12-30: 4 of 6 systems need attention"
    assert lines[1].startswith("  fraud-hold-agent")


def test_the_report_date_defaults_to_today(write, capsys):
    main(["check", str(write(inventory()))])
    assert f"as of {dt.date.today()}" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["yesterday", "2026-02-30", "1999-12-31", "2101-01-01"])
def test_a_bad_report_date_is_refused(value, capsys):
    with pytest.raises(SystemExit) as caught:
        main(["check", str(SAMPLE), "--as-of", value])
    assert caught.value.code == 2


@pytest.mark.parametrize(
    ("gate", "code"),
    [
        (None, 0),
        ("failed", 1),
        ("missing", 1),
        ("stale", 1),
        ("thin", 1),
        ("tier-conflict", 1),
        ("undecided", 1),
        ("not-declared", 0),
        ("not-declared,failed", 1),
        ("not-declared, failed", 1),
    ],
)
def test_the_gate_is_off_unless_asked_for(gate, code):
    arguments = ["check", str(SAMPLE), *AS_OF] + (["--fail-on", gate] if gate else [])
    assert main(arguments) == code


@pytest.mark.parametrize(
    "gate",
    ["failed", "missing", "stale", "thin", "tier-conflict", "undecided", "not-declared"],
)
def test_the_gate_passes_when_its_condition_is_absent(write, gate):
    from evidence_samples import every_record

    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    risk = next(r for r in every_record() if r["kind"] == "risk_assessment")
    write({"records": [*records, risk | {"assessed_tier": 3}]}, "e.yaml")
    path = write(inventory(system(evidence="e.yaml")))
    assert main(["check", str(path), *AS_OF, "--fail-on", gate]) == 0


def test_the_gate_catches_a_system_with_no_bank_tier(write):
    item = system()
    del item["declared_tier"]
    assert main(["check", str(write(inventory(item))), *AS_OF, "--fail-on", "not-declared"]) == 1


def test_an_unknown_gate_is_refused():
    with pytest.raises(SystemExit) as caught:
        main(["check", str(SAMPLE), *AS_OF, "--fail-on", "vibes"])
    assert caught.value.code == 2


def test_the_gate_still_writes_the_report(tmp_path):
    out = tmp_path / "new" / "report.html"
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(out), "--fail-on", "failed"]) == 1
    assert out.exists()


def test_an_input_error_writes_no_report(write, tmp_path):
    out = tmp_path / "report.html"
    path = write(inventory(system(evidence="none.yaml")))
    assert main(["check", str(path), *AS_OF, "--html", str(out)]) == 2
    assert not out.exists()


def test_a_report_never_overwrites_the_inventory_or_its_evidence(write, capsys):
    write({"records": []}, "e.yaml")
    path = write(inventory(system(evidence="e.yaml")))
    for target in (path, path.parent / "e.yaml"):
        before = target.read_bytes()
        assert main(["check", str(path), *AS_OF, "--json", str(target)]) == 2
        assert target.read_bytes() == before


def test_the_two_reports_cannot_share_a_file(tmp_path):
    out = str(tmp_path / "same")
    assert main(["check", str(SAMPLE), *AS_OF, "--json", out, "--html", out]) == 2


def test_an_unwritable_target_is_an_error_not_a_crash(tmp_path, capsys):
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(tmp_path)]) == 2
    assert "cannot be written" in capsys.readouterr().err


def test_a_settled_tier_no_longer_trips_the_gate(write, tmp_path):
    from evidence_samples import every_record

    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    risk = next(r for r in every_record() if r["kind"] == "risk_assessment")
    write({"records": [*records, risk | {"assessed_tier": 2}]}, "e.yaml")
    factors = {"data_sensitivity": "customer_or_financial"}  # undecided, Tier 2 or 3
    path = write(inventory(system(evidence="e.yaml", factors=factors, declared_tier=2)))
    out = tmp_path / "r.html"
    code = main(["check", str(path), *AS_OF, "--html", str(out), "--fail-on", "undecided"])
    assert code == 0
    assert "a current risk assessment settles it" in Page(out.read_text("ascii")).text


def test_the_committed_sample_reports_are_current(sample):
    """The reviewed sample. When a change is meant, regenerate and read the difference."""
    folder = SAMPLE.parent / "reports"
    assert (folder / "report.html").read_text("ascii") == sample[0]
    assert json.loads((folder / "report.json").read_text("ascii")) == sample[1]


def one_page(write, tmp_path, records=None, **overrides) -> str:
    if records is not None:
        write({"records": records}, "e.yaml")
        overrides["evidence"] = "e.yaml"
    out = tmp_path / "one.html"
    main(["check", str(write(inventory(system(**overrides)))), *AS_OF, "--html", str(out)])
    return Page(out.read_text("ascii")).text


OPEN = {"decision_consequence": "decision_support", "autonomy": "autonomous", "impact": "low"}


def test_a_tier_that_cannot_be_narrowed_says_so(write, tmp_path, capsys):
    # Hand check: no riskier than Tier 1, and only as risky as Tier 4 at the least.
    factors = OPEN | {"data_sensitivity": "none", "reversibility": "partly_reversible"}
    text = one_page(write, tmp_path, factors=factors | {"decision_consequence": "information_only"})
    assert "The rules cannot decide or narrow the tier." in text
    assert "Tier undecided: a person must decide" in text
    assert "Tier conflict" not in text
    assert "Undecided (" not in text
    assert "No gaps found" not in text


def test_a_system_with_no_bank_tier_says_so(write, tmp_path):
    text = one_page(write, tmp_path, declared_tier=None)
    assert "Not set" in text
    assert "No bank tier" in text
    assert "The bank has not set a tier. The rules give Tier 3." in text


def test_an_incomplete_record_shows_what_is_left_out(write, tmp_path):
    from evidence_samples import record

    records = [
        record("approval", date=None, performed_by=None, source=None),
        record("validation", date="2026-12-31"),
    ]
    text = one_page(write, tmp_path, records=records)
    assert "Undated, Performer not stated. No source" in text
    assert "Has no date. Does not say who performed it. Has no source" in text
    assert "1 dated after the report date, not counted" in text


def test_a_long_gap_list_reads_as_a_sentence(sample):
    text = Page(sample[0]).text
    assert "Failed: shutdown test and decision rebuild test" in text
    assert "adversarial test, decision rebuild test and internal audit" in text


def test_the_printed_line_counts_each_kind_of_gap(capsys):
    main(["check", str(SAMPLE), *AS_OF])
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 5
    assert lines[2].startswith("  collections-outreach-agent: 6 missing, 1 thin. ")


def test_a_tier_question_without_gaps_is_printed_plainly(write, capsys):
    from evidence_samples import every_record

    write({"records": every_record()}, "e.yaml")
    main(["check", str(write(inventory(system(evidence="e.yaml", declared_tier=None)))), *AS_OF])
    assert "memo-helper: no evidence gaps. The bank has not set a tier." in capsys.readouterr().out


# The remaining tests come from the independent review of batch 4.


def complete(tier: int) -> list[dict]:
    from evidence_samples import every_record

    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    risk = next(r for r in every_record() if r["kind"] == "risk_assessment")
    return [*records, risk | {"assessed_tier": tier}]


TWO_OR_THREE = {"data_sensitivity": "customer_or_financial"}


def run_all(write, tmp_path, *extra: str, **overrides):
    html, data = tmp_path / "x.html", tmp_path / "x.json"
    path = write(inventory(system(evidence="e.yaml", **overrides)))
    code = main(["check", str(path), *AS_OF, "--html", str(html), "--json", str(data), *extra])
    return code, Page(html.read_text("ascii")).text, json.loads(data.read_text("ascii"))


def test_a_bank_stricter_than_the_range_has_nothing_left_to_decide(write, tmp_path):
    write({"records": complete(1)}, "e.yaml")
    code, text, data = run_all(
        write, tmp_path, "--fail-on", "undecided", factors=TWO_OR_THREE, declared_tier=1
    )
    assert (code, data["summary"]["undecided"], data["summary"]["needing_attention"]) == (0, 0, 0)
    assert "A person must decide" not in text


def test_a_settled_system_does_not_ask_for_a_decision(write, tmp_path):
    write({"records": complete(2)}, "e.yaml")
    _, text, data = run_all(write, tmp_path, factors=TWO_OR_THREE, declared_tier=2)
    assert "A person must decide" not in text
    assert data["systems"][0]["needs_tier_decision"] is False


def test_an_open_tier_asks_for_a_decision(sample):
    assert "No rule decides this combination. A person must decide." in Page(sample[0]).text


@pytest.fixture
def bank(write):
    write("Signed minutes.", "minutes.txt")
    from evidence_samples import record

    write({"records": [record("approval", source="minutes.txt")]}, "e.yaml")
    return write(inventory(system(evidence="e.yaml")))


def test_a_report_never_replaces_a_source_document(bank):
    minutes = bank.parent / "minutes.txt"
    assert main(["check", str(bank), *AS_OF, "--html", str(minutes)]) == 2
    assert minutes.read_text() == "Signed minutes."


def test_a_second_name_for_an_input_is_still_the_input(bank):
    other = bank.parent / "other.json"
    os.link(bank, other)
    assert main(["check", str(bank), *AS_OF, "--json", str(other)]) == 2
    assert other.read_text().startswith("format: 1")


def test_when_one_report_cannot_be_written_the_other_is_left_alone(bank, tmp_path):
    old = tmp_path / "old.html"
    old.write_text("previous report")
    command = ["check", str(bank), *AS_OF, "--html", str(old), "--json"]
    assert main([*command, str(tmp_path)]) == 2
    assert main([*command, str(bank / "x.json")]) == 2
    assert old.read_text() == "previous report"
    assert not list(tmp_path.glob("*draft")) + list(tmp_path.glob(".*draft"))


def test_a_repeated_gate_option_adds_up():
    command = ["check", str(SAMPLE), *AS_OF, "--fail-on"]
    assert main([*command, "failed", "--fail-on", "not-declared"]) == 1


def test_a_gate_named_twice_is_reported_once(capsys):
    main(["check", str(SAMPLE), *AS_OF, "--fail-on", "failed,failed"])
    assert capsys.readouterr().err == "Gate: found failed\n"


def test_the_page_says_who_set_the_evidence_windows(sample, write, tmp_path):
    assert "(this project's default)" in Page(sample[0]).text
    out = tmp_path / "w.html"
    path = write(inventory(freshness={"tier_1_months": 60}))
    main(["check", str(path), *AS_OF, "--html", str(out)])
    text = Page(out.read_text("ascii")).text
    assert "60 months at Tier 1 and 12 months at other tiers (set by the bank)" in text


def test_a_reader_can_see_where_a_source_link_goes(sample):
    assert "example.com/bank/fraud-hold-agent/shutdown-test" in Page(sample[0]).text


def test_unrequested_evidence_is_mentioned(write, tmp_path):
    from evidence_samples import record

    write({"records": [record("validation", date="2001-01-01")]}, "e.yaml")
    factors = {
        "decision_consequence": "information_only",
        "autonomy": "human_controlled",
        "data_sensitivity": "none",
    }
    _, text, _ = run_all(write, tmp_path, factors=factors, declared_tier=4)
    assert "1 supplied, not asked for here" in text


def test_a_failed_control_comes_before_paperwork_at_a_stricter_tier(write, capsys):
    from evidence_samples import record

    write({"records": [record("shutdown_test", result="fail")]}, "bad.yaml")
    top = {
        "decision_consequence": "direct_action",
        "reversibility": "irreversible",
        "impact": "high",
        "autonomy": "autonomous",
    }
    paperwork = system(id="paperwork", factors=top, declared_tier=1)
    failed = system(id="failed", evidence="bad.yaml")
    main(["check", str(write(inventory(paperwork, failed))), *AS_OF])
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(":")[0].strip() for line in lines[1:]] == ["failed", "paperwork"]


def test_a_draft_never_replaces_an_input(write):
    write({"records": []}, ".r.html.draft")
    path = write(inventory(system(evidence=".r.html.draft")))
    assert main(["check", str(path), *AS_OF, "--html", str(path.parent / "r.html")]) == 2
    assert (path.parent / ".r.html.draft").read_text() == "records: []\n"


def test_the_page_names_a_factor_the_profile_leaves_out(sample):
    text = Page(sample[0]).text
    assert "does not mention it: data sensitivity (customer or financial)." in text
