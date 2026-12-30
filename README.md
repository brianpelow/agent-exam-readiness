# agent-exam-readiness

**Find out which of a bank's AI systems have failed, missing or outdated evidence, before an examiner asks.**

[![CI](https://github.com/brianpelow/agent-exam-readiness/actions/workflows/ci.yml/badge.svg)](https://github.com/brianpelow/agent-exam-readiness/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

In November 2026 the Office of the Comptroller of the Currency (OCC) gave its examiners a [framework](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html) for looking at how banks use generative and agentic AI. It names 16 components and four illustrative risk tiers. This tool reads a list of a bank's AI systems and the evidence behind them, places each system in a tier by a rule you can read, and reports which evidence has failed, is missing, is out of date or is incomplete.

> **What this is not.** The OCC wrote the framework for examiners. It sets no supervisory expectations, and the OCC does not expect banks to use it to assess themselves. The tier rules and the evidence list here are my own reading. A clean report shows that records are complete and current. It does not show compliance, and it does not predict an exam result.

![First page of the sample report. Four of six systems need attention.](docs/sample-report.png)

## Run it

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/brianpelow/agent-exam-readiness
cd agent-exam-readiness
uv run exam-readiness check examples/synthetic-bank/inventory.yaml \
  --as-of 2026-12-30 --html out/report.html --json out/report.json
```

Open `out/report.html`. The bank is made up, and its gaps are deliberate:

- The **fraud hold agent** failed its shutdown test, and only 22 of 25 sampled decisions could be rebuilt from its records.
- The **payment release agent** acts alone and moves money that cannot be recovered, which makes it Tier 1. The bank rated it Tier 2. A new version shipped in November, so nine September records no longer count.
- The **collections agent** fits none of the tier rules. The report says it can only be Tier 1 or 2, and that a person has to decide. The bank had it at Tier 3.

The [finished reports](examples/synthetic-bank/reports) are in the repository.

## Use it on your own systems

1. List each system with seven risk factors. [Inventory format](docs/inventory-format.md) defines every value.
2. Record the evidence you have: a few fields, a date, who did the work and a link to the source. [Rules](docs/rules.md) lists the record for each component.
3. Run `uv run exam-readiness check your-inventory.yaml --html report.html`.

An inventory describes where controls are weak. Keep real ones out of public repositories. `uv run exam-readiness validate` checks the format without assessing anything.

To stop a pipeline on specific findings, name them. The gate is off unless you ask for it.

```bash
uv run exam-readiness check inventory.yaml --fail-on failed,tier-conflict
```

Exit code 1 means a named finding was present. Exit code 2 means the input was refused.

## How it decides

**Tiers come from rules.** Each rule reads one of the OCC's tier profiles and uses only the factors that profile mentions. The result names the rule. A test walks all 720 combinations of factor values and confirms that no system can match two tiers.

**Unclear cases go to a person.** The rules decide 88 of those 720 combinations. For most of the others, the tool narrows the answer to a range, because a system at least as risky as a Tier 2 system cannot be looser than Tier 2. It never picks a tier inside the range.

**The bank's tier stands.** When the bank rates a system as less risky than the rules do, the report shows both ratings and flags the difference.

**Evidence has to say something.** A shutdown test needs a date, a result and a time to stop. Evidence lasts six months at Tier 1 and twelve months elsewhere, and none of it survives a material change to the system. A bank can set its own windows, and the report says when it has.

**The same input and date give the same bytes.** The report date is today unless you pass `--as-of`. There is no language model, no network call and no overall score.

## Limits

- The tool checks what a record states. It cannot tell whether the record is true.
- It does not assess agent identity, delegation or signing, and every report says so.
- It covers OCC Bulletin 2026-54 only. The OCC plans to update the framework, and the rules will need to follow.
- Version 1.0 is a release candidate. No bank has used it.

## Design records

| Decision | Record |
|---|---|
| Input is a strict subset of YAML | [ADR 0001](docs/adr/0001-input-is-a-strict-subset-of-yaml.md) |
| Tiers are declared rules | [ADR 0002](docs/adr/0002-tiers-are-declared-rules-not-a-score.md) |
| Undecided systems get a range | [ADR 0003](docs/adr/0003-undecided-systems-get-a-range.md) |
| Evidence is a short structured record | [ADR 0004](docs/adr/0004-evidence-is-a-short-structured-record.md) |
| The report has no overall score | [ADR 0005](docs/adr/0005-the-report-has-no-overall-score.md) |

[CONTRIBUTING.md](CONTRIBUTING.md) has the rules for changes. If you work in model risk, audit or supervision and disagree with a rule, please open an issue that names it.

## Related work

- [ai-governance-framework](https://github.com/brianpelow/ai-governance-framework) sets out the controls this tool looks for evidence of.
- [compliance-chaos-engineer](https://github.com/brianpelow/compliance-chaos-engineer) tests whether governance controls catch a failure.
- [genai-trace-conformance](https://github.com/brianpelow/genai-trace-conformance) checks the telemetry an AI system emits.

Apache-2.0. Built with AI assistance, disclosed in each commit.
