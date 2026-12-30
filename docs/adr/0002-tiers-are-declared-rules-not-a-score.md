# ADR 0002: Tiers are declared rules, not a score

Status: accepted, 2026-12-30

## Context

Section 3 of the OCC's supervisory framework (Bulletin 2026-54) names seven factors and describes four illustrative tiers in prose. It says the factors combine into a composite tier and does not say how. A weighted score would have to invent weights, and nobody could trace a result back to the source.

## Decision

Each rule in `src/exam_readiness/tiers.py` reads one tier profile and uses only the factors that profile mentions. The first match decides, and the result names the rule.

The value scale for each factor is ours. So is the reading of each profile. Where the wording leaves room, the rule takes the narrower reading, so an uncertain system goes to a person instead of a low tier:

- **Tier 1.** The profile covers partly autonomous systems and does not define the term. Here it means the system acts alone on some cases. A person watching in real time is `human_on_the_loop`, which only the Tier 2 profile names.
- **Tier 1 and 2A.** `direct_action` includes a final decision made without a person, such as real-time credit decisioning.
- **Tier 3.** High-weight decision support appears only in the Tier 2 profile, so it never lands in Tier 3.
- **Tier 4.** The profile rules out customer and financial data, direct action, and any use a person does not fully control. The rule also rules out any other sensitive data and high-weight decision support. A system the profile rules out cannot be Tier 4 even when no rule decides, so a bank tier of 4 is flagged.

Two of the seven factors, explainability and provenance, appear in no tier profile. They are reported and do not move the tier.

A profile can also be silent on a factor that matters. The Tier 4 profile does not mention impact or reversibility, so a high-impact tool that a person fully controls is still Tier 4. The rule follows the profile, and below Tier 1 the report names any of the five scored factors that is at its riskiest value and missing from the profile.

## Consequences

A reader can check any result by hand. A test walks every combination of factor values and confirms that no system matches two tiers. If the OCC revises a profile, the change is confined to one table, its tests and the counts in ADR 0003.
