# ADR 0006: When the framework changes

Status: accepted, 2026-12-30

## Context

The OCC says it will update the framework as the technology and its examiners' experience develop. Other guidance is moving too. A report that does not say which rules it used cannot be compared with a later one, and a rule set that quietly falls behind is worse than none.

## Decision

The tool supports one framework, and one edition of it at a time. Both reports name the rule set, and the JSON names the edition. An older edition stays available as an older release. Supporting several frameworks at once would need a shared vocabulary that none of them publishes, and each result would become harder to trace to its source.

| What changes | What happens |
|---|---|
| The OCC revises a tier profile | Change the one rule, its tests and the counts in ADR 0003. Raise `rule_set` |
| The OCC adds, removes or renames a component | Change the component table. Raise `rule_set`, and record the new edition |
| This project corrects its own reading | Raise `rule_set` |
| A JSON field is removed, renamed or changes meaning | Raise `report_format` |
| An inventory or evidence field changes meaning | Raise `format` in both kinds of file, require it in evidence files, and refuse the old one with a message that names the version |

A test holds a fingerprint of the rules and fails when they change without a new number. Every rise in `rule_set` has a "Results that change" entry in the changelog, written from the difference in the sample report.

If the OCC revises the framework before this project follows, the README says so on the day it is noticed.

## What is being watched

- The OCC and the other agencies plan a request for information on banks' use of AI, including generative and agentic AI. It had not been published as of December 30, 2026.
- Current model risk guidance (OCC Bulletin 2026-13 and SR 26-2, April 2026) leaves generative and agentic AI out of its scope. The framework still has a model risk component, so the `validation` record and its fields are this project's choice.
- Proposed third-party risk guidance (OCC Bulletin 2026-46) was not final as of December 30, 2026. Comments closed on December 16, after an extension in Bulletin 2026-57. It could change what the `vendor_review` record should hold.

## Consequences

A bank that upgrades can see which results moved because the rules did. Someone who wants another framework has to write another tool.
