from __future__ import annotations

from itertools import product

import pytest

from exam_readiness.inventory import FACTORS
from exam_readiness.tiers import RULES, classify, compare

PAYMENT_AGENT = {
    "decision_consequence": "direct_action",
    "reversibility": "irreversible",
    "impact": "high",
    "autonomy": "autonomous",
    "data_sensitivity": "customer_or_financial",
    "explainability": "traceable",
    "provenance": "in_house",
}
SUPERVISED_EMAIL = PAYMENT_AGENT | {
    "reversibility": "partly_reversible",
    "impact": "moderate",
    "autonomy": "human_on_the_loop",
}
UNDERWRITING = SUPERVISED_EMAIL | {"decision_consequence": "high_weight_decision_support"}
MEMO_SUMMARY = PAYMENT_AGENT | {
    "decision_consequence": "decision_support",
    "reversibility": "reversible",
    "impact": "low",
    "autonomy": "human_in_the_loop",
    "data_sensitivity": "limited",
}
WRITING_TOOL = MEMO_SUMMARY | {
    "decision_consequence": "information_only",
    "autonomy": "human_controlled",
    "data_sensitivity": "none",
}


# The kinds of system are the OCC framework's own examples. The factor values are
# this project's, chosen to describe each one.
@pytest.mark.parametrize(
    ("factors", "tier", "rule"),
    [
        (PAYMENT_AGENT, 1, "TIER-1"),
        (SUPERVISED_EMAIL, 2, "TIER-2A"),
        (UNDERWRITING, 2, "TIER-2B"),
        (MEMO_SUMMARY, 3, "TIER-3"),
        (WRITING_TOOL, 4, "TIER-4"),
        (WRITING_TOOL | {"decision_consequence": "decision_support"}, 4, "TIER-4"),
    ],
)
def test_each_rule_decides_the_kind_of_system_it_was_written_for(factors, tier, rule):
    result = classify(factors)
    assert (result.tier, result.rule_id) == (tier, rule)


# One factor away from the rule, so the rule must not fire.
@pytest.mark.parametrize(
    ("factors", "change", "rule"),
    [
        (PAYMENT_AGENT, {"decision_consequence": "high_weight_decision_support"}, "TIER-1"),
        (PAYMENT_AGENT, {"reversibility": "reversible"}, "TIER-1"),
        (PAYMENT_AGENT, {"impact": "moderate"}, "TIER-1"),
        (PAYMENT_AGENT, {"autonomy": "human_in_the_loop"}, "TIER-1"),
        (SUPERVISED_EMAIL, {"decision_consequence": "decision_support"}, "TIER-2A"),
        (SUPERVISED_EMAIL, {"impact": "low"}, "TIER-2A"),
        (SUPERVISED_EMAIL, {"autonomy": "autonomous"}, "TIER-2A"),
        (UNDERWRITING, {"decision_consequence": "decision_support"}, "TIER-2B"),
        (UNDERWRITING, {"impact": "low"}, "TIER-2B"),
        (UNDERWRITING, {"autonomy": "human_in_the_loop"}, "TIER-2B"),
        (MEMO_SUMMARY, {"decision_consequence": "information_only"}, "TIER-3"),
        (MEMO_SUMMARY, {"reversibility": "partly_reversible"}, "TIER-3"),
        (MEMO_SUMMARY, {"autonomy": "human_on_the_loop"}, "TIER-3"),
        (MEMO_SUMMARY, {"data_sensitivity": "confidential"}, "TIER-3"),
        (WRITING_TOOL, {"decision_consequence": "direct_action"}, "TIER-4"),
        (WRITING_TOOL, {"decision_consequence": "high_weight_decision_support"}, "TIER-4"),
        (WRITING_TOOL, {"autonomy": "human_in_the_loop"}, "TIER-4"),
        (WRITING_TOOL, {"data_sensitivity": "limited"}, "TIER-4"),
    ],
)
def test_one_changed_factor_stops_the_rule(factors, change, rule):
    assert classify(factors | change).rule_id != rule


def test_a_combination_no_rule_decides_is_left_undecided():
    result = classify(PAYMENT_AGENT | {"impact": "moderate"})
    assert result.tier is None
    assert result.rule_id == "TIER-UNDECIDED"


def test_an_undecided_result_says_what_kept_each_rule_from_firing():
    blocked = classify(PAYMENT_AGENT | {"impact": "moderate"}).blocked_by
    assert blocked["TIER-1"] == ("impact",)
    assert blocked["TIER-2A"] == ("autonomy",)


def test_a_decided_result_names_the_factors_that_decided_it():
    assert classify(WRITING_TOOL).decided_by == (
        "decision_consequence",
        "autonomy",
        "data_sensitivity",
    )


def test_no_combination_matches_two_tiers():
    for values in product(*FACTORS.values()):
        factors = dict(zip(FACTORS, values, strict=True))
        tiers = {rule.tier for rule in RULES if not rule.blockers(factors)}
        assert len(tiers) <= 1, factors


@pytest.mark.parametrize("factor", ["explainability", "provenance"])
def test_factors_the_profiles_never_mention_do_not_move_the_tier(factor):
    results = {classify(PAYMENT_AGENT | {factor: value}).tier for value in FACTORS[factor]}
    assert results == {1}


# Worked by hand. An autonomous agent is at least as risky as the same agent with a
# person watching (Tier 2), and no riskier than the Tier 1 payment agent.
def test_an_undecided_system_is_narrowed_to_the_tiers_its_neighbors_allow():
    result = classify(SUPERVISED_EMAIL | {"autonomy": "autonomous"})
    assert (result.tier, result.strictest, result.loosest) == (None, 1, 2)


def test_a_reviewed_summary_that_sees_customer_data_is_tier_2_or_3():
    result = classify(MEMO_SUMMARY | {"data_sensitivity": "customer_or_financial"})
    assert (result.tier, result.strictest, result.loosest) == (None, 2, 3)


def test_a_decided_system_has_a_range_of_one():
    result = classify(MEMO_SUMMARY)
    assert (result.strictest, result.loosest) == (3, 3)


def test_more_risk_never_loosens_the_range():
    scored = list(FACTORS)[:5]
    for values in product(*(FACTORS[name] for name in scored)):
        factors = PAYMENT_AGENT | dict(zip(scored, values, strict=True))
        here = classify(factors)
        assert here.strictest <= here.loosest, factors
        for name in scored:
            position = FACTORS[name].index(factors[name])
            if position:
                riskier = classify(factors | {name: FACTORS[name][position - 1]})
                assert riskier.strictest <= here.strictest, (factors, name)
                assert riskier.loosest <= here.loosest, (factors, name)


@pytest.mark.parametrize(
    ("declared", "factors", "expected"),
    [
        (2, PAYMENT_AGENT, "bank_less_strict"),
        (1, SUPERVISED_EMAIL, "bank_stricter"),
        (2, SUPERVISED_EMAIL, "agree"),
        (None, SUPERVISED_EMAIL, "not_declared"),
        (2, SUPERVISED_EMAIL | {"autonomy": "autonomous"}, "undecided"),
        (3, SUPERVISED_EMAIL | {"autonomy": "autonomous"}, "bank_less_strict"),
        (1, MEMO_SUMMARY | {"data_sensitivity": "customer_or_financial"}, "bank_stricter"),
        (None, SUPERVISED_EMAIL | {"autonomy": "autonomous"}, "undecided"),
    ],
)
def test_the_banks_tier_is_compared_never_replaced(declared, factors, expected):
    assert compare(declared, classify(factors)) == expected


def test_a_risky_factor_the_profile_leaves_out_is_named():
    risky = WRITING_TOOL | {"impact": "high", "reversibility": "irreversible"}
    assert classify(risky).tier == 4
    assert classify(risky).not_weighed == ("reversibility", "impact")
    assert classify(WRITING_TOOL).not_weighed == ()


def test_nothing_is_flagged_at_the_strictest_tier():
    assert classify(PAYMENT_AGENT).not_weighed == ()
