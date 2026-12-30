from __future__ import annotations

import datetime as dt

import pytest
from conftest import assess_file, inventory, system
from evidence_samples import FIELDS, every_record, record

from exam_readiness.components import COMPONENTS
from exam_readiness.errors import InputError

AS_OF = dt.date(2026, 12, 30)
TIER_1 = {
    "decision_consequence": "direct_action",
    "reversibility": "irreversible",
    "impact": "high",
    "autonomy": "autonomous",
    "data_sensitivity": "customer_or_financial",
    "provenance": "vendor_service",
}
TIER_4 = {
    "decision_consequence": "information_only",
    "autonomy": "human_controlled",
    "data_sensitivity": "none",
}


@pytest.fixture
def run(write):
    """Assess one Tier 1 vendor system (unless changed) with the given records."""

    def _run(records: list | None, as_of: dt.date = AS_OF, freshness=None, **overrides):
        settings = {"factors": TIER_1, "declared_tier": 1} | overrides
        if records is not None:
            write({"records": records}, "evidence/one.yaml")
            settings["evidence"] = "evidence/one.yaml"
        extra = {"freshness": freshness} if freshness else {}
        path = write(inventory(system(**settings), **extra))
        return assess_file(path, as_of).systems[0]

    return _run


def component(result, component_id: str):
    return next(c for c in result.components if c.id == component_id)


def item(result, kind: str):
    return next(i for c in result.components for i in c.items if i.kind == kind)


def test_all_sixteen_components_appear_in_order_with_no_evidence(run):
    result = run(None)
    assert [c.id for c in result.components] == [f"2.{n}" for n in range(1, 17)]
    assert {c.status for c in result.components} == {"missing"}


def test_complete_current_evidence_is_ready(run):
    result = run(every_record())
    assert {c.id: c.status for c in result.components if c.status != "ready"} == {}
    assert result.needs_attention is False


# One change to a complete record: the check fires. The test above is the near miss.
@pytest.mark.parametrize(
    ("kind", "change", "status"),
    [
        ("purpose_statement", {"permitted_uses": None}, "thin"),
        ("purpose_statement", {"permitted_uses": []}, "thin"),
        ("purpose_statement", {"prohibited_actions": None}, "thin"),
        ("purpose_statement", {"escalation_trigger": None}, "thin"),
        ("risk_assessment", {"assessed_tier": None}, "thin"),
        ("risk_assessment", {"assessed_tier": 2}, "thin"),
        ("risk_assessment", {"rationale": None}, "thin"),
        ("oversight_review", {"reviewer_role": None}, "thin"),
        ("oversight_review", {"can_stop_system": None}, "thin"),
        ("oversight_review", {"can_stop_system": False}, "failed"),
        ("oversight_review", {"overrides_logged": False}, "failed"),
        ("approval", {"approved_by": None}, "thin"),
        ("approval", {"approved_by": "Head of Credit"}, "thin"),
        ("approval", {"approved_by": "HEAD OF CREDIT."}, "thin"),
        ("approval", {"approved": None}, "thin"),
        ("approval", {"approved": False}, "failed"),
        ("validation", {"result": None}, "thin"),
        ("validation", {"result": "fail"}, "failed"),
        ("validation", {"repeated_runs": 1}, "thin"),
        ("data_review", {"data_sources": None}, "thin"),
        ("data_review", {"access_reviewed": False}, "failed"),
        ("privacy_review", {"retention_days": None}, "thin"),
        ("privacy_review", {"vendor_training_blocked": False}, "failed"),
        ("compliance_review", {"obligations": None}, "thin"),
        ("compliance_review", {"outputs_tested": False}, "failed"),
        ("vendor_review", {"provider": None}, "thin"),
        ("vendor_review", {"incident_notice_hours": None}, "thin"),
        ("vendor_review", {"change_notice_days": None}, "thin"),
        ("shutdown_test", {"result": "fail"}, "failed"),
        ("shutdown_test", {"seconds_to_stop": None}, "thin"),
        ("fallback_test", {"result": "fail"}, "failed"),
        ("fallback_test", {"fallback": None}, "thin"),
        ("security_test", {"result": "fail"}, "failed"),
        ("security_test", {"threats_tested": ["prompt_injection"]}, "thin"),
        ("security_test", {"threats_tested": ["excessive_permissions"]}, "thin"),
        ("monitoring_review", {"measures": None}, "thin"),
        ("monitoring_review", {"alert_threshold": None}, "thin"),
        ("monitoring_review", {"breaches_escalated": False}, "failed"),
        ("adversarial_test", {"result": "fail"}, "failed"),
        ("adversarial_test", {"cases_run": 0}, "thin"),
        ("decision_rebuild", {"decisions_sampled": 0, "decisions_rebuilt": 0}, "thin"),
        ("decision_rebuild", {"decisions_rebuilt": None}, "thin"),
        ("decision_rebuild", {"decisions_rebuilt": 24}, "failed"),
        ("decision_rebuild", {"decisions_rebuilt": 26}, "thin"),
        ("internal_audit", {"independent_of_builders": False}, "failed"),
        ("internal_audit", {"overdue_findings": 1}, "failed"),
        ("internal_audit", {"overdue_findings": None}, "thin"),
        ("management_report", {"reported_to": None}, "thin"),
        ("management_report", {"matches_inventory": False}, "failed"),
    ],
)
def test_one_damaged_field_opens_exactly_one_gap(run, kind, change, status):
    records = [record(k, **(change if k == kind else {})) for k in FIELDS]
    result = run(records)
    found = {i.kind: i.status for c in result.components for i in c.items if i.status != "ready"}
    assert found == {kind: status}
    assert len(item(result, kind).reasons) == 1


@pytest.mark.parametrize("kind", list(FIELDS))
def test_each_kind_of_record_is_missed_when_absent(run, kind):
    result = run([record(k) for k in FIELDS if k != kind])
    gaps = [i.kind for c in result.components for i in c.items if i.status == "missing"]
    assert gaps == [kind]


@pytest.mark.parametrize("name", ["date", "performed_by", "source"])
def test_a_record_must_say_when_who_and_where(run, name):
    records = [record(k, **({name: None} if k == "approval" else {})) for k in FIELDS]
    assert item(run(records), "approval").status == "thin"


# Freshness. Tier 1 evidence lasts six calendar months.
@pytest.mark.parametrize(("date", "status"), [("2026-06-30", "ready"), ("2026-06-29", "stale")])
def test_tier_1_evidence_lasts_six_months_to_the_day(run, date, status):
    assert item(run([record("approval", date=date)]), "approval").status == status


@pytest.mark.parametrize(("date", "status"), [("2025-12-30", "ready"), ("2025-12-29", "stale")])
def test_other_tiers_get_twelve_months(run, date, status):
    result = run(
        [record("approval", date=date)],
        factors={},
        declared_tier=3,
        last_material_change="2025-01-01",
    )
    assert result.checked_as == 3
    assert item(result, "approval").status == status


def test_a_short_month_ends_the_window_on_its_last_day(run):
    records = [record("approval", date="2026-08-31")]
    change = {"last_material_change": "2026-01-01"}
    assert item(run(records, dt.date(2027, 2, 28), **change), "approval").status == "ready"
    assert item(run(records, dt.date(2027, 3, 1), **change), "approval").status == "stale"


def test_a_bank_can_shorten_the_window(run):
    result = run([record("approval")], freshness={"tier_1_months": 2})
    assert item(result, "approval").status == "stale"


@pytest.mark.parametrize(("changed", "status"), [("2026-10-01", "ready"), ("2026-10-02", "stale")])
def test_a_material_change_makes_earlier_evidence_stale(run, changed, status):
    result = run([record("approval")], last_material_change=changed)
    assert item(result, "approval").status == status


# Several records of one kind.
def test_the_latest_record_counts_even_when_an_older_one_passed(run):
    records = [
        record("shutdown_test", date="2026-11-01", result="fail"),
        record("shutdown_test", date="2026-10-01"),
    ]
    assert item(run(records), "shutdown_test").status == "failed"


def test_two_records_on_one_day_count_as_the_worse(run):
    records = [record("shutdown_test"), record("shutdown_test", result="fail")]
    assert item(run(records), "shutdown_test").status == "failed"


def test_an_undated_record_is_a_gap_even_beside_a_dated_one(run):
    records = [record("approval", date=None), record("approval")]
    assert item(run(records), "approval").status == "thin"


def test_blanking_a_later_failure_does_not_bring_back_an_older_pass(run):
    older = record("shutdown_test", date="2026-08-01")
    for blank in ({"result": None}, {"result": None, "date": None}):
        records = [older, record("shutdown_test", **blank)]
        assert item(run(records), "shutdown_test").status == "thin"


def test_a_record_dated_after_the_report_is_ignored_and_mentioned(run):
    found = item(run([record("approval", date="2026-12-31")]), "approval")
    assert found.status == "missing"
    assert "after the report date" in found.notes[0]


def test_failed_outranks_stale_and_every_reason_is_kept(run):
    found = item(run([record("shutdown_test", date="2025-01-01", result="fail")]), "shutdown_test")
    assert found.status == "failed"
    assert len(found.reasons) == 3  # failed, older than the window, before the last change


def test_a_component_takes_the_status_of_its_worst_item(run):
    result = run([record("shutdown_test"), record("fallback_test", result="fail")])
    assert component(result, "2.10").status == "failed"


# Which components apply.
def test_vendor_review_does_not_apply_to_a_system_built_in_house(run):
    result = run(None, factors=TIER_1 | {"provenance": "in_house"})
    assert component(result, "2.9").status == "not_applicable"


def test_tier_4_expects_a_shorter_list(run):
    result = run(None, factors=TIER_4, declared_tier=4)
    expected = [c.id for c in result.components if c.status == "missing"]
    assert expected == ["2.1", "2.2", "2.4", "2.6", "2.7", "2.11", "2.16"]
    assert component(result, "2.10").status == "not_expected"


def test_evidence_nobody_asked_for_still_counts_when_it_shows_a_failure(run):
    result = run([record("shutdown_test", result="fail")], factors=TIER_4, declared_tier=4)
    assert component(result, "2.10").status == "failed"


# Tier conflict and strictness.
@pytest.mark.parametrize(
    ("declared", "factors", "checked_as"),
    [
        (4, TIER_1, 1),  # rules stricter than the bank
        (1, TIER_4, 1),  # bank stricter than the rules
        (2, TIER_1 | {"impact": "moderate"}, 1),  # undecided, could be Tier 1
        (3, {"data_sensitivity": "customer_or_financial"}, 2),  # undecided, 2 or 3
        (None, TIER_4, 4),
    ],
)
def test_evidence_is_held_to_the_stricter_reading(run, declared, factors, checked_as):
    result = run(None, declared_tier=declared, factors=factors)
    assert result.checked_as == checked_as
    assert result.system.declared_tier == declared


@pytest.mark.parametrize(
    ("declared", "factors", "attention"),
    [
        (1, TIER_1, False),
        (2, TIER_1, True),
        (None, TIER_1, True),
    ],
)
def test_a_tier_question_alone_needs_attention(run, declared, factors, attention):
    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    records.append(record("risk_assessment", assessed_tier=declared or 1))
    assert run(records, declared_tier=declared, factors=factors).needs_attention is attention


def test_a_stricter_bank_tier_alone_needs_no_attention(run):
    result = run(every_record(), factors=TIER_4 | {"provenance": "vendor_service"})
    assert (result.comparison, result.needs_attention) == ("bank_stricter", False)


def test_identity_delegation_and_signing_are_reported_as_not_assessed(run):
    assert component(run(every_record()), "2.11").not_assessed == (
        "agent identity",
        "delegation",
        "signing",
    )


def test_systems_come_worst_first(write):
    risky = system(id="b-risky", factors=TIER_1, declared_tier=1)
    write({"records": [record("shutdown_test", result="fail")]}, "bad.yaml")
    failed = system(id="c-failed", factors=TIER_1, declared_tier=1, evidence="bad.yaml")
    low = system(id="a-low", factors=TIER_4, declared_tier=4)
    path = write(inventory(low, risky, failed))
    order = [s.system.id for s in assess_file(path, AS_OF).systems]
    assert order == ["c-failed", "b-risky", "a-low"]


def test_a_change_after_the_report_date_is_an_input_error(run):
    with pytest.raises(InputError) as caught:
        run(None, last_material_change="2026-12-31")
    assert [str(p) for p in caught.value.problems] == [
        "systems[0].last_material_change: is after the report date 2026-12-30"
    ]


def test_the_component_table_matches_the_framework():
    assert len(COMPONENTS) == 16
    pillars = {name for c in COMPONENTS for name in c.pillars}
    assert pillars == {"Purpose", "Risk", "Control", "Oversight", "Resilience", "Assurance"}
    assert [c.id for c in COMPONENTS if len(c.pillars) == 2] == ["2.3", "2.11"]


@pytest.mark.parametrize(
    ("source", "reason"),
    [(None, "has no source"), ("documents/none.txt", "its source file is missing or empty")],
)
def test_a_record_without_a_usable_source_is_thin(run, source, reason):
    found = item(run([record("approval", source=source)]), "approval")
    assert (found.status, found.reasons) == ("thin", (reason,))


def test_a_security_test_names_only_the_threat_it_left_out(run):
    records = [record("security_test", threats_tested=["prompt_injection"])]
    (reason,) = item(run(records), "security_test").reasons
    assert "excessive permissions" in reason
    assert "prompt injection" not in reason


def test_missing_evidence_with_nothing_ignored_gives_no_reason(run):
    found = item(run(None), "approval")
    assert (found.reasons, found.notes) == ((), ())


def test_a_list_of_blanks_is_thin(run):
    found = item(run([record("data_review", data_sources=[" "])]), "data_review")
    assert found.status == "thin"


# The remaining tests come from the independent review of batch 3.


def test_an_undated_failure_is_not_hidden_by_a_dated_pass(run):
    records = [record("shutdown_test"), record("shutdown_test", date=None, result="fail")]
    assert item(run(records), "shutdown_test").status == "failed"


def test_a_later_record_is_mentioned_even_when_an_earlier_one_counts(run):
    records = [record("approval"), record("approval", date="2026-12-31", approved=False)]
    found = item(run(records), "approval")
    assert (found.status, len(found.notes)) == ("ready", 1)


@pytest.mark.parametrize("change", [{"date": "2025-01-01"}, {"seconds_to_stop": None}])
def test_unrequested_evidence_never_opens_a_lesser_gap(run, change):
    result = run([record("shutdown_test", **change)], factors=TIER_4, declared_tier=4)
    assert component(result, "2.10").status == "not_expected"


def test_thin_vendor_terms_do_not_count_for_a_system_built_in_house(run):
    in_house = TIER_1 | {"provenance": "in_house"}
    result = run([record("vendor_review", provider=None)], factors=in_house)
    assert component(result, "2.9").status == "not_applicable"


# Exactly on the limit, so the check must not fire.
@pytest.mark.parametrize(
    ("kind", "change"),
    [
        ("validation", {"repeated_runs": 2}),
        ("adversarial_test", {"cases_run": 1}),
        ("decision_rebuild", {"decisions_sampled": 1, "decisions_rebuilt": 1}),
        ("privacy_review", {"retention_days": 0}),
        ("security_test", {"threats_tested": ["Prompt injection", "excessive-permissions"]}),
    ],
)
def test_a_value_on_the_limit_is_ready(run, kind, change):
    assert item(run([record(kind, **change)]), kind).status == "ready"


def test_the_last_year_of_the_calendar_does_not_crash(run):
    late = dt.date(9999, 12, 30)
    assert item(run([record("approval", date="9999-12-01")], late), "approval").status == "ready"


# A person settles an undecided tier with a complete, current risk assessment.
MODERATE = TIER_1 | {"impact": "moderate"}  # undecided, Tier 1 or 2


def test_a_current_risk_assessment_settles_an_undecided_tier(run):
    records = [r for r in every_record() if r["kind"] != "risk_assessment"]
    records.append(record("risk_assessment", assessed_tier=2))
    result = run(records, factors=MODERATE, declared_tier=2)
    assert (result.tier.tier, result.comparison) == (None, "settled_by_bank")
    assert (result.checked_as, result.needs_attention) == (2, False)


@pytest.mark.parametrize(
    ("declared", "change", "comparison"),
    [
        (2, {"assessed_tier": 1}, "undecided"),
        (2, {"assessed_tier": 2, "date": "2026-01-01"}, "undecided"),
        (2, {"assessed_tier": 2, "rationale": None}, "undecided"),
        (3, {"assessed_tier": 3}, "bank_less_strict"),
        (None, {"assessed_tier": 2}, "undecided"),
    ],
)
def test_anything_less_leaves_the_tier_open(run, declared, change, comparison):
    result = run([record("risk_assessment", **change)], factors=MODERATE, declared_tier=declared)
    assert (result.comparison, result.checked_as) == (comparison, 1)


# The remaining tests come from the final independent review.


@pytest.mark.parametrize(
    ("kind", "name"), [(kind, name) for kind, fields in FIELDS.items() for name in fields]
)
def test_leaving_out_any_field_makes_the_record_thin(run, kind, name):
    found = item(run([record(kind, **{name: None})]), kind)
    assert (found.status, len(found.reasons)) == ("thin", 1)


FAILED = {"date": "2026-10-10", "result": "fail"}


@pytest.mark.parametrize(
    ("later", "status"),
    [
        ({"date": "2026-10-11"}, "ready"),
        ({"date": "2026-10-11", "result": None}, "failed"),
        ({"date": "2026-10-11", "source": None}, "failed"),
    ],
)
def test_only_a_complete_later_record_clears_a_failure(run, later, status):
    records = [record("shutdown_test", **FAILED), record("shutdown_test", **later)]
    assert item(run(records), "shutdown_test").status == status


def test_a_blank_record_cannot_hide_a_failure_nobody_asked_about(run):
    records = [
        record("shutdown_test", **FAILED),
        {"kind": "shutdown_test", "date": "2026-10-11"},
    ]
    result = run(records, factors=TIER_4, declared_tier=4)
    assert component(result, "2.10").status == "failed"


def test_a_failure_cleared_once_stays_cleared(run):
    records = [
        record("shutdown_test", **FAILED),
        record("shutdown_test", date="2026-10-11"),
        record("shutdown_test", date="2026-10-12", source=None),
    ]
    assert item(run(records), "shutdown_test").status == "thin"


@pytest.mark.parametrize("answer", [None, False])
def test_vendor_training_is_not_asked_of_a_system_built_in_house(run, answer):
    in_house = TIER_1 | {"provenance": "in_house"}
    records = [record("privacy_review", vendor_training_blocked=answer)]
    assert item(run(records, factors=in_house), "privacy_review").status == "ready"


def test_every_standing_failure_is_named(run):
    records = [
        record("oversight_review", can_stop_system=False),
        record("oversight_review", date="2026-10-05", overrides_logged=False, can_stop_system=None),
    ]
    found = item(run(records), "oversight_review")
    assert found.status == "failed"
    assert any("overrides are not logged" in reason for reason in found.reasons)
    assert any("cannot stop the system" in reason for reason in found.reasons)


def test_the_same_failure_twice_is_named_once(run):
    records = [record("shutdown_test", **FAILED), record("shutdown_test", **FAILED)]
    assert len(item(run(records), "shutdown_test").reasons) == 1


# The remaining tests come from the board review.


def test_a_settled_tier_uses_its_own_time_limit(run):
    # Seven months old: past the Tier 1 limit, inside the Tier 2 limit.
    change = {"last_material_change": "2026-01-01", "factors": MODERATE, "declared_tier": 2}
    records = [record("risk_assessment", assessed_tier=2, date="2026-05-20")]
    assert run(records, **change).comparison == "settled_by_bank"
    records = [record("risk_assessment", assessed_tier=1, date="2026-05-20")]
    result = run(records, **(change | {"declared_tier": 1}))
    assert result.comparison == "undecided"


INDEPENDENT = (
    "risk_assessment",
    "validation",
    "security_test",
    "adversarial_test",
    "decision_rebuild",
    "internal_audit",
)


@pytest.mark.parametrize("kind", INDEPENDENT)
@pytest.mark.parametrize("performer", ["Head of Credit", "Credit Head", "HEAD, CREDIT"])
def test_an_owner_cannot_perform_independent_work(run, kind, performer):
    assert item(run([record(kind, performed_by=performer)]), kind).status == "thin"


@pytest.mark.parametrize("performer", ["Head of Credit Audit", "Credit Operations"])
def test_a_different_role_can(run, performer):
    records = [record("internal_audit", performed_by=performer)]
    assert item(run(records), "internal_audit").status == "ready"


def test_an_owner_may_write_the_purpose_statement(run):
    records = [record("purpose_statement", performed_by="Head of Credit")]
    assert item(run(records), "purpose_statement").status == "ready"


def test_one_source_behind_several_records_is_mentioned(run):
    shared = item(run([record("approval"), record("validation")]), "approval")
    assert shared.notes == ("same source as 1 other kind of record",)
    assert item(run([record("approval")]), "approval").notes == ()


def test_threats_the_framework_names_are_mentioned_without_a_gap(run):
    found = item(run([record("security_test")]), "security_test")
    assert found.status == "ready"
    assert found.notes == ("does not mention data poisoning, model extraction, data leakage",)
    every = [
        "prompt_injection",
        "excessive_permissions",
        "data_poisoning",
        "model_extraction",
        "data_leakage",
    ]
    assert item(run([record("security_test", threats_tested=every)]), "security_test").notes == ()


def test_evidence_dated_on_the_report_date_counts(run):
    assert item(run([record("approval", date="2026-12-30")]), "approval").status == "ready"


def test_several_records_sharing_a_source_are_counted(run):
    records = [record("approval"), record("validation"), record("internal_audit")]
    assert item(run(records), "approval").notes == ("same source as 2 other kinds of record",)


def test_other_failures_are_named_by_date(run):
    records = [
        record("decision_rebuild", date="2026-11-01", decisions_sampled=5, decisions_rebuilt=4),
        record("decision_rebuild", date=None, decisions_sampled=8, decisions_rebuilt=2),
    ]
    dated, undated = "only 4 of 5 decisions", "only 2 of 8 decisions"
    both = item(run(records), "decision_rebuild").reasons
    assert any(dated in reason and "(record dated 2026-11-01)" in reason for reason in both)
    assert any(undated in reason for reason in both)


def test_a_second_undated_failure_is_named(run):
    records = [
        record("decision_rebuild", date=None, decisions_sampled=5, decisions_rebuilt=4),
        record("decision_rebuild", date=None, decisions_sampled=8, decisions_rebuilt=2),
    ]
    reasons = item(run(records), "decision_rebuild").reasons
    assert "only 2 of 8 decisions could be rebuilt (undated record)" in reasons


def test_no_other_record_can_settle_a_tier(run):
    from evidence_samples import every_record

    others = [r for r in every_record() if r["kind"] != "risk_assessment"]
    assert run(others, factors=MODERATE, declared_tier=2).comparison == "undecided"


def test_records_with_no_source_are_not_called_shared(run):
    records = [record("approval", source=None), record("validation", source=None)]
    assert item(run(records), "approval").notes == ()


def test_a_blank_threat_list_gets_one_reason_and_no_note(run):
    assert item(run([record("security_test", threats_tested=[])]), "security_test").notes == ()


def test_a_failure_does_not_repeat_what_another_record_left_out(run):
    records = [record("shutdown_test", result="fail"), record("shutdown_test", date=None)]
    assert item(run(records), "shutdown_test").reasons == ("the test failed",)


def test_an_older_record_that_passed_is_not_brought_back_by_a_thin_one(run):
    old = {"last_material_change": "2024-01-01"}
    records = [record("approval", date="2025-01-01"), record("approval", source=None)]
    assert item(run(records, **old), "approval").status == "thin"
