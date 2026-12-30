"""Risk tiers. Ordered rules over seven factors; the first match decides.

The OCC framework describes four illustrative tiers in prose and publishes no
formula. Each rule below is this project's reading of one tier profile, using
only the factors that profile mentions. A combination that no rule decides
is left for a person, but its neighbors still limit the answer: a
system at least as risky as a Tier 2 system on every factor cannot be looser
than Tier 2. The result carries that range.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .inventory import FACTORS

UNDECIDED = "TIER-UNDECIDED"

# Raised whenever a change to any rule could change a result. See ADR 0006.
RULE_SET = 2

# The factors any tier profile mentions. Explainability and provenance appear in
# none of them, so they are reported but do not move the tier.
SCORED = ("decision_consequence", "reversibility", "impact", "autonomy", "data_sensitivity")


@dataclass(frozen=True)
class TierRule:
    id: str
    tier: int
    summary: str
    needs: Mapping[str, tuple[str, ...]]

    def blockers(self, factors: Mapping[str, str]) -> tuple[str, ...]:
        """The factors that keep this rule from firing. Empty means it fires."""
        return tuple(name for name, allowed in self.needs.items() if factors[name] not in allowed)

    def covers_from_below(self, factors: Mapping[str, str]) -> bool:
        """True when some system in this tier is no riskier than `factors`."""
        return all(
            _rank(name, factors[name]) <= max(_rank(name, value) for value in allowed)
            for name, allowed in self.needs.items()
        )

    def covers_from_above(self, factors: Mapping[str, str]) -> bool:
        """True when some system in this tier is at least as risky as `factors`."""
        return all(
            _rank(name, factors[name]) >= min(_rank(name, value) for value in allowed)
            for name, allowed in self.needs.items()
        )


def _ruled_out_of_tier_4(factors: Mapping[str, str]) -> bool:
    """What the OCC's Tier 4 profile rules out, whatever the other factors say."""
    return (
        factors["decision_consequence"] == "direct_action"
        or factors["data_sensitivity"] == "customer_or_financial"
        or factors["autonomy"] != "human_controlled"
    )


def _rank(name: str, value: str) -> int:
    """Position on the factor's scale. Zero is the riskiest."""
    return FACTORS[name].index(value)


RULES: tuple[TierRule, ...] = (
    TierRule(
        "TIER-1",
        1,
        "Acts directly, is hard to undo, has high impact and runs with little supervision",
        {
            "decision_consequence": ("direct_action",),
            "reversibility": ("irreversible", "partly_reversible"),
            "impact": ("high",),
            "autonomy": ("autonomous", "partly_autonomous"),
        },
    ),
    TierRule(
        "TIER-2A",
        2,
        "Acts directly with a person watching, at moderate or high impact",
        {
            "decision_consequence": ("direct_action",),
            "impact": ("high", "moderate"),
            "autonomy": ("human_on_the_loop",),
        },
    ),
    TierRule(
        "TIER-2B",
        2,
        "Weighs heavily on a decision with a person watching, at moderate or high impact",
        {
            "decision_consequence": ("high_weight_decision_support",),
            "impact": ("high", "moderate"),
            "autonomy": ("human_on_the_loop",),
        },
    ),
    TierRule(
        "TIER-3",
        3,
        "Supports a decision a person must review, with limited data and output that can be undone",
        {
            "decision_consequence": ("decision_support",),
            "reversibility": ("reversible",),
            "autonomy": ("human_in_the_loop",),
            "data_sensitivity": ("limited", "none"),
        },
    ),
    TierRule(
        "TIER-4",
        4,
        "Takes no action, sees no sensitive data and is fully controlled by a person",
        {
            "decision_consequence": ("decision_support", "information_only"),
            "autonomy": ("human_controlled",),
            "data_sensitivity": ("none",),
        },
    ),
)


@dataclass(frozen=True)
class TierResult:
    tier: int | None
    rule_id: str
    summary: str
    strictest: int
    loosest: int
    decided_by: tuple[str, ...] = ()
    not_weighed: tuple[str, ...] = ()
    blocked_by: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


def _not_weighed(rule: TierRule, factors: Mapping[str, str]) -> tuple[str, ...]:
    """Factors at their riskiest value that the tier profile does not mention.

    Tier 1 is already the strictest, so nothing there could matter.
    """
    if rule.tier == 1:
        return ()
    return tuple(
        name for name in SCORED if name not in rule.needs and _rank(name, factors[name]) == 0
    )


def classify(factors: Mapping[str, str]) -> TierResult:
    """The tier for these factors, or an undecided result that says why."""
    for rule in RULES:
        if not rule.blockers(factors):
            return TierResult(
                rule.tier,
                rule.id,
                rule.summary,
                strictest=rule.tier,
                loosest=rule.tier,
                decided_by=tuple(rule.needs),
                not_weighed=_not_weighed(rule, factors),
            )
    loosest = min((r.tier for r in RULES if r.covers_from_below(factors)), default=4)
    if _ruled_out_of_tier_4(factors):
        loosest = min(loosest, 3)
    return TierResult(
        None,
        UNDECIDED,
        "No rule decides this combination",
        strictest=max((r.tier for r in RULES if r.covers_from_above(factors)), default=1),
        loosest=loosest,
        blocked_by={rule.id: rule.blockers(factors) for rule in RULES},
    )


def compare(declared: int | None, result: TierResult) -> str:
    """How the bank's own tier relates to the rules' result. Tier 1 is the strictest."""
    if declared is not None and declared > result.loosest:
        return "bank_less_strict"
    if declared is not None and declared < result.strictest:
        return "bank_stricter"
    if result.tier is None:
        return "undecided"
    return "not_declared" if declared is None else "agree"
