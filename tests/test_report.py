from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import subprocess
import sys
from html import unescape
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
    assert lines[0] == "4 of 6 systems need attention: Example Bank (synthetic), as of 2026-12-30"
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


def test_an_open_tier_with_one_choice_left_reads_plainly(write, tmp_path):
    # Hand check: no riskier than Tier 3 on any factor, and not fully human controlled.
    factors = {"decision_consequence": "information_only"}
    text = one_page(write, tmp_path, factors=factors)
    assert "The rules cannot decide, but allow only Tier 3." in text
    assert "Tier undecided: these rules allow 3. You decide, with the system's owner" in text


@pytest.mark.parametrize(
    "change",
    [
        {"decision_consequence": "direct_action"},
        {"data_sensitivity": "customer_or_financial"},
        {"autonomy": "human_in_the_loop"},
        {"autonomy": "human_on_the_loop"},
        {"autonomy": "partly_autonomous"},
        {"autonomy": "autonomous"},
    ],
)
def test_what_the_tier_4_profile_rules_out_never_settles_at_tier_4(write, tmp_path, change):
    write({"records": complete(4)}, "e.yaml")
    allowed = {
        "decision_consequence": "information_only",
        "autonomy": "human_controlled",
        "data_sensitivity": "confidential",
    }
    settled = run_all(write, tmp_path, factors=allowed, declared_tier=4)[2]["systems"][0]
    assert settled["comparison"] == "settled_by_bank"
    code, _, data = run_all(
        write, tmp_path, "--fail-on", "tier-conflict", factors=allowed | change, declared_tier=4
    )
    assert (code, data["systems"][0]["comparison"]) == (1, "bank_less_strict")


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
    assert (
        "Failed: shutdown test and decision reconstruction test (only 22 of 25 decisions could be"
        in text
    )
    assert "adversarial test, decision reconstruction test and internal audit" in text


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
    main(["check", str(SAMPLE), *AS_OF, "--fail-on", "undecided,undecided"])
    assert capsys.readouterr().err == "Gate: found undecided (collections-outreach-agent)\n"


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
    write({"records": [record("shutdown_test")]}, "tested.yaml")
    paperwork = system(id="paperwork", factors=top, declared_tier=1, evidence="tested.yaml")
    failed = system(id="failed", evidence="bad.yaml")
    untested = system(id="untested", factors=top, declared_tier=1)
    main(["check", str(write(inventory(paperwork, failed, untested))), *AS_OF])
    lines = [line for line in capsys.readouterr().out.splitlines() if "names no" not in line]
    order = [line.split(":")[0].strip() for line in lines[1:]]
    assert order == ["untested", "failed", "paperwork"]


def test_a_draft_never_replaces_anything_beside_the_report(write):
    write({"records": []}, ".r.html.draft")
    path = write(inventory(system(evidence=".r.html.draft")))
    assert main(["check", str(path), *AS_OF, "--html", str(path.parent / "r.html")]) == 0
    assert (path.parent / ".r.html.draft").read_text() == "records: []\n"


def test_the_page_names_a_factor_the_profile_leaves_out(sample):
    text = Page(sample[0]).text
    assert "does not mention it: data sensitivity (customer or financial)." in text


# The remaining tests come from the board review.


GATE = ["check", str(SAMPLE), *AS_OF, "--fail-on"]


def test_deleting_failed_evidence_does_not_pass_the_documented_gate(write):
    from evidence_samples import record

    documented = "failed,missing,thin,tier-conflict,not-declared"
    assert f"--fail-on {documented}" in (SAMPLE.parents[2] / "README.md").read_text("utf-8")
    kept = [r for r in complete(3) if r["kind"] != "security_test"]
    path = write(inventory(system(evidence="e.yaml")))
    failed, blanked = record("security_test", result="fail"), record("security_test", result=None)
    for records in ([*kept, failed], kept, [*kept, blanked]):
        write({"records": records}, "e.yaml")
        assert main(["check", str(path), *AS_OF, "--fail-on", documented]) == 1


def test_gating_failed_alone_warns(capsys):
    main([*GATE, "failed"])
    assert "Add missing and thin." in capsys.readouterr().err
    main([*GATE, "failed,missing"])
    assert "Add thin." in capsys.readouterr().err
    main([*GATE, "failed,missing,thin"])
    assert "Add " not in capsys.readouterr().err


def test_the_gate_names_the_systems(capsys):
    assert main([*GATE, "tier-conflict,not-declared"]) == 1
    assert capsys.readouterr().err == (
        "Gate: found tier-conflict (collections-outreach-agent, payment-release-agent)\n"
    )


def test_the_gate_can_be_limited_to_one_owners_systems(capsys):
    one = ["--system", "credit-memo-summarizer"]
    assert main([*GATE, "failed,missing", *one]) == 0
    assert "4 of 6 systems" in capsys.readouterr().out
    assert main([*GATE, "failed,missing", *one, "--system", "fraud-hold-agent"]) == 1


def test_an_unknown_system_is_refused_so_a_typo_cannot_pass_the_gate(capsys):
    assert main([*GATE, "failed,missing", "--system", "fraud-hold"]) == 2
    assert "no system called fraud-hold" in capsys.readouterr().err


def test_a_planted_link_cannot_redirect_a_report(tmp_path, monkeypatch):
    victim = tmp_path / "victim.txt"
    victim.write_text("precious")
    monkeypatch.setattr("exam_readiness.cli.secrets.token_hex", lambda size: "0")
    (tmp_path / ".r.html.0.draft").symlink_to(victim)
    out = tmp_path / "r.html"
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(out)]) == 2
    assert victim.read_text() == "precious"


def test_a_report_path_that_is_a_link_is_replaced_not_followed(tmp_path):
    victim, out = tmp_path / "victim.txt", tmp_path / "r.html"
    victim.write_text("precious")
    out.symlink_to(victim)
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(out)]) == 0
    assert victim.read_text() == "precious"


def test_when_the_second_report_cannot_be_placed_the_first_is_put_back(tmp_path, monkeypatch):
    old, new = tmp_path / "r.html", tmp_path / "r.json"
    old.write_text("previous report")
    real = Path.replace

    def refuse_json(self, target):
        if str(target).endswith(".json"):
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", refuse_json)
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(old), "--json", str(new)]) == 2
    assert old.read_text() == "previous report"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.html"]


def test_two_outputs_with_one_name_leave_the_file_alone(tmp_path):
    out = tmp_path / "same"
    out.write_text("previous report")
    assert main(["check", str(SAMPLE), *AS_OF, "--json", str(out), "--html", str(out)]) == 2
    assert out.read_text() == "previous report"


def test_a_bug_has_its_own_exit_code(monkeypatch, capsys):
    monkeypatch.setattr("exam_readiness.cli.assess", lambda *a: 1 / 0)
    assert main(["check", str(SAMPLE), *AS_OF]) == 3
    assert "Please report it" in capsys.readouterr().err


def test_typed_text_never_starts_a_line_a_ci_system_would_read(write, capsys):
    main(["check", str(write(inventory(institution="::error::forged ##vso[x] ###[y]"))), *AS_OF])
    main(["validate", str(write("format: 1\n'::error::forged': 1\n", "bad.yaml"))])
    captured = capsys.readouterr()
    lines = (captured.out + captured.err).splitlines()
    assert "::error::forged" in captured.out
    assert "::error::forged" in captured.err
    assert not any(line.startswith("::") for line in lines)
    assert "# #vso[x] # # #[y]" in captured.out
    assert "##" not in captured.out + captured.err


def test_text_in_a_crash_cannot_reach_a_ci_system(monkeypatch, capsys):
    def crash(*_):
        raise RuntimeError("a\n::error::forged ##[error]b")

    monkeypatch.setattr("exam_readiness.cli.assess", crash)
    assert main(["check", str(SAMPLE), *AS_OF]) == 3
    err = capsys.readouterr().err
    assert "forged" in err
    assert "##" not in err
    assert not any(line.startswith("::") for line in err.splitlines())


def test_a_draft_that_cannot_be_finished_is_removed(tmp_path, monkeypatch):
    class FullDisk(io.BytesIO):
        def write(self, _):
            raise OSError(28, "No space left on device")

    def full(descriptor, _):
        os.close(descriptor)
        return FullDisk()

    monkeypatch.setattr("exam_readiness.cli.os.fdopen", full)
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(tmp_path / "r.html")]) == 2
    assert list(tmp_path.iterdir()) == []


def test_json_from_a_real_bank_is_marked_confidential(write, tmp_path, sample):
    out = tmp_path / "r.json"
    main(["check", str(write(inventory(synthetic=False))), *AS_OF, "--json", str(out)])
    assert json.loads(out.read_text("ascii"))["handling"] == "confidential"
    assert sample[1]["handling"] == "none"


def test_page_one_states_the_decisions_before_the_table(sample):
    text = Page(sample[0]).text
    decisions = (
        "Three decisions are yours: whether the 2 systems with a failed control keep running "
        "while they are fixed, whether the 2 systems held to Tier 1 with no current shutdown test "
        "keep running until they are tested, and which tier applies to the 2 systems the bank "
        "rates less strictly than these rules allow. Until a tier is settled, evidence is checked "
        "at the stricter one. The owners named below close the other gaps."
    )
    assert text.index(decisions) < text.index("System and owner")


def test_page_one_says_why_a_control_failed_and_who_must_decide(sample):
    page_one = Page(sample[0]).text.split("Evidence for each system")[0]
    assert "privacy review (bank data can be used to train a vendor's model)" in page_one
    assert (
        "the bank says 3, these rules allow only 1 or 2. You decide, with the system's owner"
        in page_one
    )
    assert "Agent identity, delegation and signing are not assessed" in page_one
    assert "The bank typed in everything here" in page_one


def test_evidence_about_to_expire_is_named(sample):
    # 2026-03-17 plus 12 months is 77 days after the report date.
    text = Page(sample[0]).text
    assert "Expiring within 90 days: Internal writing assistant, 8 records, the first on" in text
    assert "the first on 2027-03-17" in text
    assistant = next(s for s in sample[1]["systems"] if s["id"] == "writing-assistant")
    assert assistant["components"][0]["evidence"][0]["expires_on"] == "2027-03-17"


@pytest.mark.parametrize(("as_of", "named"), [("2026-07-03", True), ("2026-07-02", False)])
def test_the_expiry_notice_starts_ninety_days_out(write, tmp_path, as_of, named):
    from evidence_samples import record

    # Dated 2025-10-01, so it expires 2026-10-01: 90 days after 2026-07-03.
    write({"records": [record("approval", date="2025-10-01")]}, "e.yaml")
    path = write(inventory(system(evidence="e.yaml", last_material_change="2025-01-01")))
    out = tmp_path / "r.html"
    main(["check", str(path), "--as-of", as_of, "--html", str(out)])
    assert ("approval to operate on 2026-10-01" in Page(out.read_text("ascii")).text) is named


def test_a_high_risk_factor_the_tier_leaves_out_shows_on_page_one(write, tmp_path):
    write({"records": complete(4)}, "e.yaml")
    factors = {
        "autonomy": "human_controlled",
        "data_sensitivity": "none",
        "impact": "high",
        "reversibility": "irreversible",
    }
    _, text, _ = run_all(write, tmp_path, factors=factors, declared_tier=4)
    assert "reversibility (irreversible) and impact (high)" in text.split("This report checks")[0]


def test_a_real_banks_report_is_marked_confidential(write, tmp_path):
    out = tmp_path / "r.html"
    main(["check", str(write(inventory(synthetic=False))), *AS_OF, "--html", str(out)])
    assert "Confidential. Describes where controls are weak." in Page(out.read_text("ascii")).text


def test_the_report_names_its_input_files_by_hash(sample):
    import hashlib

    inputs = sample[1]["inputs"]
    assert len(inputs) == 7
    assert inputs[0]["file"] == "inventory.yaml"
    assert inputs[0]["sha256"] == hashlib.sha256(SAMPLE.read_bytes()).hexdigest()


def test_an_open_tier_says_how_to_settle_it_and_what_is_closest(sample):
    text = Page(sample[0]).text
    assert "To settle it, set the bank's tier to one these rules allow" in text
    assert "Closest to Tier 1, which needs impact high. Here impact is moderate." in text


def lead(write, tmp_path, *systems: dict) -> str:
    """The sentence under the headline for a bank with these systems."""
    out = tmp_path / "lead.html"
    path = write(inventory(*systems))
    assert main(["check", str(path), *AS_OF, "--html", str(out)]) == 0
    return unescape(out.read_text("ascii").split('<p class="lead">')[1].split("</p>")[0])


ONLY_GAPS = "The owners named below close the gaps."
OTHER_GAPS = ONLY_GAPS.replace("the gaps", "the other gaps")
ONE = "One decision is yours:"
MEANWHILE = "Until a tier is settled, evidence is checked at the stricter one."


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({}, ONLY_GAPS),
        (
            {"declared_tier": None},
            f"{ONE} which tier the bank gives the system that has none. {OTHER_GAPS}",
        ),
        (
            {"declared_tier": 4},
            f"{ONE} which tier applies to the system the bank rates less strictly than these "
            f"rules allow. {MEANWHILE} {OTHER_GAPS}",
        ),
        (
            {"factors": TWO_OR_THREE, "declared_tier": 2},
            f"{ONE} which tier applies to the system these rules cannot place. "
            f"{MEANWHILE} {OTHER_GAPS}",
        ),
    ],
)
def test_the_lead_names_only_the_decisions_that_exist(write, tmp_path, change, said):
    assert lead(write, tmp_path, system(**change)) == said


def test_the_lead_is_empty_when_nothing_needs_attention(write, tmp_path):
    write({"records": complete(3)}, "e.yaml")
    assert lead(write, tmp_path, system(evidence="e.yaml")) == ""


def test_the_lead_names_a_failure_alone(write, tmp_path):
    from evidence_samples import record

    records = [r for r in complete(3) if r["kind"] != "security_test"]
    write({"records": [*records, record("security_test", result="fail")]}, "e.yaml")
    assert lead(write, tmp_path, system(evidence="e.yaml")) == (
        f"{ONE} whether the system with a failed control keeps running while it is fixed."
    )


def test_an_open_tier_inside_a_range_names_the_range(write, tmp_path):
    _, text, _ = run_all_without_evidence(write, tmp_path)
    assert "Tier undecided: these rules allow 2 or 3. You decide, with the system's owner" in text
    assert "no gaps in the records supplied" not in text
    assert "Expiring within" not in text


def run_all_without_evidence(write, tmp_path):
    write({"records": []}, "e.yaml")
    return run_all(write, tmp_path, factors=TWO_OR_THREE, declared_tier=2)


def test_one_clear_system_reads_in_the_singular(write, tmp_path):
    write({"records": complete(3)}, "e.yaml")
    assert "1 system has no gaps in the records supplied" in run_all(write, tmp_path)[1]


def test_a_new_first_report_is_removed_when_the_second_cannot_be_written(tmp_path, monkeypatch):
    real = Path.replace

    def refuse_json(self, target):
        if str(target).endswith(".json"):
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", refuse_json)
    outputs = ["--html", str(tmp_path / "r.html"), "--json", str(tmp_path / "r.json")]
    assert main(["check", str(SAMPLE), *AS_OF, *outputs]) == 2
    assert list(tmp_path.iterdir()) == []


def test_a_long_gate_line_is_cut(write, capsys):
    systems = [system(id=f"s{number}", declared_tier=None) for number in range(7)]
    main(["check", str(write(inventory(*systems))), *AS_OF, "--fail-on", "not-declared"])
    line = capsys.readouterr().err
    assert line == "Gate: found not-declared (s0, s1, s2, s3, s4 and 2 more)\n"


@pytest.mark.parametrize(
    ("source", "check"),
    [
        ("https://example.com/x", "link_not_opened"),
        ("doc.txt", "file_present"),
        ("empty.txt", "file_missing_or_empty"),
        ("absent.txt", "file_missing_or_empty"),
        (None, "none"),
    ],
)
def test_the_json_says_how_each_source_was_checked(write, tmp_path, source, check):
    from evidence_samples import record

    write("minutes", "doc.txt")
    write("", "empty.txt")
    write({"records": [record("approval", source=source)]}, "e.yaml")
    found = [
        item
        for component in run_all(write, tmp_path)[2]["systems"][0]["components"]
        for item in component["evidence"]
        if item["kind"] == "approval"
    ]
    assert found[0]["source_check"] == check


# The remaining tests come from the second, cold board review.


def test_an_untested_tier_1_system_is_a_decision_until_it_has_a_ready_test(write, tmp_path):
    factors = {
        "decision_consequence": "direct_action",
        "reversibility": "irreversible",
        "impact": "high",
        "autonomy": "autonomous",
    }
    asks = "held to Tier 1 with no current shutdown test"
    for records, expected in ([], True), (complete(1), False):
        write({"records": records}, "e.yaml")
        change = system(evidence="e.yaml", factors=factors, declared_tier=1)
        assert (asks in lead(write, tmp_path, change)) is expected


def test_stale_evidence_names_the_change_that_caused_it(sample):
    page_one = Page(sample[0]).text.split("Evidence for each system")[0]
    assert "Stale since the change on 2026-11-16: human oversight review, validation" in page_one


def test_the_gate_says_which_record_and_why(capsys):
    main([*GATE, "failed,missing,thin", "--system", "fraud-hold-agent"])
    assert capsys.readouterr().err.splitlines()[1:] == [
        "  fraud-hold-agent shutdown_test failed: the test failed",
        "  fraud-hold-agent decision_rebuild failed: only 22 of 25 decisions could be rebuilt",
    ]


def test_a_long_list_of_gated_records_is_cut(write, capsys):
    systems = [system(id=f"s{number}") for number in range(9)]
    main(["check", str(write(inventory(*systems))), *AS_OF, "--fail-on", "missing"])
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 52
    assert lines[1] == "  s0 purpose_statement missing: no record"
    assert lines[-1].startswith("  and ")


def test_a_blank_bank_tier_does_not_pass_quietly(capsys):
    main([*GATE, "tier-conflict"])
    assert "Add not-declared." in capsys.readouterr().err


def test_a_system_with_no_evidence_file_says_so(write, capsys):
    main(["check", str(write(inventory())), *AS_OF])
    assert "memo-helper: the inventory names no evidence file" in capsys.readouterr().out


def test_an_undecided_system_has_no_rule_in_the_json(sample):
    systems = {s["id"]: s for s in sample[1]["systems"]}
    assert systems["collections-outreach-agent"]["rule"] is None
    assert systems["fraud-hold-agent"]["rule"] == "TIER-1"


def test_a_record_that_leaves_out_who_and_where_has_nulls(write, tmp_path):
    from evidence_samples import record

    write({"records": [record("approval", performed_by=None, source=None)]}, "e.yaml")
    components = run_all(write, tmp_path)[2]["systems"][0]["components"]
    found = next(i for c in components for i in c["evidence"] if i["kind"] == "approval")
    assert (found["performed_by"], found["source"]) == (None, None)


@pytest.mark.parametrize("target", ["", "/"])
def test_a_target_that_is_not_a_file_is_refused(target):
    assert main(["check", str(SAMPLE), *AS_OF, "--html", target]) == 2


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_a_named_pipe_is_never_replaced(tmp_path):
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    assert main(["check", str(SAMPLE), *AS_OF, "--json", str(pipe)]) == 2
    assert pipe.is_fifo()
    assert [p.name for p in tmp_path.iterdir()] == ["pipe"]


def test_stopping_between_two_reports_puts_the_first_back(tmp_path, monkeypatch):
    old = tmp_path / "r.html"
    old.write_text("previous report")
    real = Path.replace

    def stop_at_json(self, target):
        if str(target).endswith(".json"):
            raise KeyboardInterrupt
        return real(self, target)

    monkeypatch.setattr(Path, "replace", stop_at_json)
    with pytest.raises(KeyboardInterrupt):
        main(["check", str(SAMPLE), *AS_OF, "--html", str(old), "--json", str(tmp_path / "r.json")])
    assert old.read_text() == "previous report"
    assert [p.name for p in tmp_path.iterdir()] == ["r.html"]


@pytest.mark.skipif(os.name == "nt", reason="needs POSIX permissions")
def test_reports_are_private_and_replacing_one_keeps_its_access(tmp_path):
    out = tmp_path / "r.html"
    command = ["check", str(SAMPLE), *AS_OF, "--html", str(out)]
    main(command)
    assert out.stat().st_mode & 0o777 == 0o600
    out.chmod(0o640)
    main(command)
    assert out.stat().st_mode & 0o777 == 0o640


def test_a_failed_control_does_not_hide_an_untested_shutdown(write, tmp_path):
    from evidence_samples import record

    factors = {
        "decision_consequence": "direct_action",
        "reversibility": "irreversible",
        "impact": "high",
        "autonomy": "autonomous",
    }
    write({"records": [record("approval", approved=False)]}, "e.yaml")
    said = lead(write, tmp_path, system(evidence="e.yaml", factors=factors, declared_tier=1))
    assert "Two decisions are yours" in said
    assert "with no current shutdown test" in said


def test_a_name_too_long_for_the_disk_is_refused(tmp_path):
    assert main(["check", str(SAMPLE), *AS_OF, "--html", str(tmp_path / ("x" * 300))]) == 2


@pytest.mark.skipif(not hasattr(os, "chown") or os.geteuid() != 0, reason="needs to change groups")
def test_replacing_a_report_keeps_its_group(tmp_path):
    out = tmp_path / "r.html"
    command = ["check", str(SAMPLE), *AS_OF, "--html", str(out)]
    main(command)
    os.chown(out, -1, 60)
    out.chmod(0o640)
    main(command)
    assert (out.stat().st_gid, out.stat().st_mode & 0o777) == (60, 0o640)


@pytest.mark.skipif(not hasattr(os, "chown"), reason="needs POSIX groups")
def test_a_group_that_cannot_be_kept_loses_access(tmp_path, monkeypatch):
    out = tmp_path / "r.html"
    command = ["check", str(SAMPLE), *AS_OF, "--html", str(out)]
    main(command)
    out.chmod(0o640)

    def refuse(*_):
        raise PermissionError

    monkeypatch.setattr("exam_readiness.cli.os.chown", refuse)
    main(command)
    assert out.stat().st_mode & 0o777 == 0o600


def test_an_undated_record_has_no_dates_in_the_json(write, tmp_path):
    from evidence_samples import record

    write({"records": [record("approval", date=None)]}, "e.yaml")
    components = run_all(write, tmp_path)[2]["systems"][0]["components"]
    found = next(i for c in components for i in c["evidence"] if i["kind"] == "approval")
    assert (found["date"], found["expires_on"]) == (None, None)


def test_evidence_that_is_only_old_does_not_blame_a_change(write, tmp_path):
    from evidence_samples import record

    write({"records": [record("approval", date="2025-10-01")]}, "e.yaml")
    text = run_all(write, tmp_path, last_material_change="2025-01-01")[1]
    assert "Stale: approval to operate" in text
    assert "Stale since the change" not in text


def test_a_tier_conflict_comes_before_paperwork_at_a_stricter_tier(write, capsys):
    strict = {
        "decision_consequence": "direct_action",
        "impact": "high",
        "autonomy": "human_on_the_loop",
    }
    paperwork = system(id="paperwork", factors=strict, declared_tier=2)
    main(["check", str(write(inventory(paperwork, system(declared_tier=4)))), *AS_OF])
    lines = [x for x in capsys.readouterr().out.splitlines() if "names no" not in x]
    assert [line.split(":")[0].strip() for line in lines[1:]] == ["memo-helper", "paperwork"]
