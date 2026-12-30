# Build contract

What v1.0 must do. Approved by the owner on 2026-12-30. Reviews are held against this page.

## Goal

Given an inventory of a bank's AI systems, report each system's risk tier, the rule that decided it, and which evidence an examiner could ask for that is missing, stale or thin.

## Decisions

- **C1. Reader.** The executive who owns the bank's AI systems. Engineers run the same tool in CI.
- **C2. Systems.** AI agents and generative AI systems are both accepted.
- **C3. Input.** A YAML inventory. Each evidence item is a short structured record with a link to its source. The tool checks the record, not the quality of the source, and says so.
- **C4. Tiering.** Ordered, declared rules over the seven factors and four illustrative tiers in OCC Bulletin 2026-54. Each result names the rule that fired. The rules are this project's reading, never presented as the OCC's.
- **C5. Undecided.** A combination that fits no tier profile is reported as needing a human decision, with the reason. It is never guessed.
- **C6. Tier conflict.** The report shows the bank's tier beside the rules' tier and flags a bank tier that is less strict. The tool never overrides the bank.
- **C7. Components.** All 16 components appear for every system.
- **C8. Not assessed.** Agent identity, delegation and signing are out of scope and reported as not assessed.
- **C9. Freshness.** Evidence lasts 6 months for Tier 1 and 12 months otherwise, and is stale at once when the system has materially changed since. Banks can change both windows.
- **C10. First page.** Systems that need attention, worst first. No overall score.
- **C11. Outputs.** One printable HTML file and JSON. A CI gate exists and is off by default.
- **C12. Demo.** A synthetic bank of about six systems with deliberate gaps.
- **C13. Wording.** Readiness, never compliance. The README says near the top that the OCC sets no expectation that banks use this framework.

## Done when

- A fresh clone produces the sample report in under 60 seconds.
- The same input and date give byte-identical output.
- Every rule has a test that makes it fire and a near miss that does not.
- CI is green and the [code-compliance-auditor](https://github.com/brianpelow/code-compliance-auditor) grades the repository A.

## Never

- No LLM, no network calls and no live connections.
- No real institution, internal project or person.
- No test weakened or removed to get a pass.
