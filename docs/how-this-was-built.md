# How this was built

An AI agent wrote this project on December 30, 2026. Brian Pelow owns it. This page records who did what and what the reviews found, because a tool that asks banks for evidence should show its own.

## Who did what

Brian chose the problem from ten options, answered the scoping questions and approved the [build contract](contract.md). He decided what counts as evidence, how long it lasts, and that the report flags the bank's tier and never overrides it.

Claude, Anthropic's AI model, did the research and wrote the code, tests and documents. For each batch, separate AI agents that had not seen the building reviewed the result against the contract and tried to break it. Brian allowed these pull requests to merge once CI and that review had passed. No person has reviewed the code line by line, and the rules would still benefit from a review by someone in model risk or supervision.

## What the reviews found

| Review | Findings | Fixed in |
|---|---|---|
| Batch 1, input format | 12 | [5f9c53b](https://github.com/brianpelow/agent-exam-readiness/commit/5f9c53b) |
| Batch 2, tier rules | 8 | [4a2912f](https://github.com/brianpelow/agent-exam-readiness/commit/4a2912f) |
| Batch 3, evidence checks | 12 | [ff15564](https://github.com/brianpelow/agent-exam-readiness/commit/ff15564) |
| Batch 4, reports and gate | 11 | [b293cca](https://github.com/brianpelow/agent-exam-readiness/commit/b293cca) |
| Batch 5, whole project | 10 | [3ee9585](https://github.com/brianpelow/agent-exam-readiness/commit/3ee9585) |
| Check of those fixes | 4 | [0d27b6b](https://github.com/brianpelow/agent-exam-readiness/commit/0d27b6b) |

Nine of the 57 were serious. One let a system hide its tier, another let an undated failure disappear behind an older pass, and a third let a report overwrite a source document.

A later review by ten AI reviewers, each with a different specialty, still found four defects that all of the above had missed:

- The gate command in the README passed when someone deleted a failed record.
- A tier the bank had settled was judged by the wrong time limit.
- A draft file could be redirected by a link planted in the output folder.
- When the second report could not be written, the first had already been replaced.

All four are fixed and have tests. The next round then found that the corrected gate still passed when a failed record was blanked instead of deleted, and that text in an inventory could reach some CI systems as a command. Those are fixed too.

Ten new reviewers then graded the merged version without seeing any earlier grade. They found, among other things, that a system using customer data could be cleared as Tier 4 on a risk assessment written by its own owner, that lost error output could look like a tripped gate, and that no test protected the rule for settling a tier. Expect more. Repeated AI review finds a great deal, and it shares blind spots with the AI that wrote the code.

## How the tests are tested

`scripts/mutate.py` forces each condition in the code to be always true, then always false, and runs the test suite each time. A version that still passes marks a condition no test protects. [tests/surviving_mutants.txt](../tests/surviving_mutants.txt) lists the ones judged harmless, and a scheduled workflow fails when a new one appears.
