# ADR 0002: Tiers are declared rules, not a score

Status: accepted, 2026-12-30

## Context

Section 3 of the OCC's supervisory framework (Bulletin 2026-54) names seven factors and describes four illustrative tiers in prose. It says the factors combine into a composite tier and does not say how. A weighted score would have to invent weights, and nobody could trace a result back to the source.

## Decision

Each rule in `src/exam_readiness/tiers.py` reads one tier profile and uses only the factors that profile mentions. The first match decides, and the result names the rule.

The value scale for each factor is ours. So is the reading of each profile. Tier 3 is the narrowest reading: high-weight decision support appears only in the Tier 2 profile, so it never lands in Tier 3.

Two of the seven factors, explainability and provenance, appear in no tier profile. They are reported and do not move the tier.

## Consequences

A reader can check any result by hand. A test walks every combination of factor values and confirms that no system matches two tiers. If the OCC revises a profile, the change is one row in one table.
