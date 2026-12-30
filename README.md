# agent-exam-readiness

**Find out which of a bank's AI systems have failed, missing or outdated evidence, before an examiner asks.**

[![CI](https://github.com/brianpelow/agent-exam-readiness/actions/workflows/ci.yml/badge.svg)](https://github.com/brianpelow/agent-exam-readiness/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Evidence describes the system that was tested. When a bank ships a new version of an AI agent, last month's test results describe a different system. This tool reads a list of a bank's AI systems and the records behind them, and reports which records have failed, gone missing, expired or left something out.

It follows the [framework](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html) the Office of the Comptroller of the Currency (OCC) gave its examiners in November 2026, with 16 components and four illustrative risk tiers.

> **What this is not.** The OCC wrote the framework for examiners. It sets no supervisory expectations and does not expect banks to use it to assess themselves. The tier rules and evidence list here are my own reading. A clean report shows that records are complete and current. It does not show compliance, and it does not predict an exam result.

![First page of the sample report. Four of six systems need attention.](docs/sample-report.png)

The bank in this sample is made up, and its gaps are deliberate:

- The **fraud hold release agent** failed its shutdown test, and only 22 of 25 sampled decisions could be rebuilt from its records.
- The **collections outreach agent** fits none of the tier rules. The report says it can only be Tier 1 or 2, and that a person must decide. The bank had it at Tier 3.
- The **payment release agent** acts alone and moves money that cannot be recovered. The rules make it Tier 1, and the bank rated it Tier 2. A new version shipped in November, so nine earlier records no longer count.
- The **customer email agent** failed its privacy review, because its vendor can train on bank data.

**If you own these systems,** open the [sample report](examples/synthetic-bank/reports/report.html) in a browser after cloning. Page one is written for you, and the rest is for your teams. **If you run them,** start here.

## Run the sample

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/brianpelow/agent-exam-readiness
cd agent-exam-readiness
uv run exam-readiness check examples/synthetic-bank/inventory.yaml --as-of 2026-12-30 --html out/report.html --json out/report.json
```

## Use it on your own systems

Start with one Tier 1 system.

1. `uv run exam-readiness template inventory --out inventory.yaml` writes a blank system to fill in. [Inventory format](docs/inventory-format.md) defines every value.
2. `uv run exam-readiness template evidence --out evidence.yaml` writes every record. Delete the ones you have no evidence for, and set `evidence: evidence.yaml` in the inventory. [Rules](docs/rules.md) says what each field means.
3. `uv run exam-readiness validate inventory.yaml` checks the format while you work.
4. `uv run exam-readiness check inventory.yaml --html report.html` writes the report.

A vendor system at Tier 1, 2 or 3 needs 17 records with 106 values between them. One at Tier 4 needs 8 records and 50 values. [Cost and upkeep](docs/cost.md) has the full count, including renewals.

An inventory describes where controls are weak. Keep real ones out of public repositories.

When a system has no tier, a person settles it by setting the bank's tier and recording a risk assessment that reaches the same one. The system's owner cannot perform that assessment.

## Gate a pipeline

The gate is off unless you name findings. This one fails the build when a system has failed, missing or incomplete evidence, or a tier that is blank or less strict than the rules allow:

```bash
uv run exam-readiness check inventory.yaml --fail-on failed,missing,thin,tier-conflict,not-declared
```

Keep all five, or deleting or blanking a record would pass. A record is `thin` when it leaves something out and `stale` when it is too old or from before the last material change. Review changes to evidence files, because deleting a later failure still passes when an older pass remains.

In a bank's own repository, pin a commit you have reviewed. `--system` gates only the systems a team owns:

```yaml
- run: >
    uvx --from git+https://github.com/brianpelow/agent-exam-readiness@COMMIT
    exam-readiness check inventory.yaml --fail-on failed,missing,thin,tier-conflict,not-declared --system fraud-hold-agent
```

A new version makes earlier evidence stale, and the gate above still passes. Add `stale` to the gate that runs before a release, and run it weekly, because evidence also expires with time. Set `last_material_change` to the day the release candidate was fixed. The ship date would make its own tests stale.

The exit code is 1 when a named finding is present, 2 when the input is refused and 3 for a bug. [Report format](docs/report-format.md) documents the JSON.

## How it decides

**Tiers come from rules you can read.** Each rule reads one OCC tier profile and uses only the factors that profile mentions. The result names the rule.

**Most combinations go to a person.** The rules decide 88 of 720 combinations of factor values. For the other 632, the tool narrows the answer to a range and never picks inside it.

**The bank's tier stands.** When it is less strict than the rules allow, the report shows both and flags the difference.

**Evidence has to say something, and it expires.** A shutdown test needs a date, a result and a time to stop. Records last six months at Tier 1 and twelve elsewhere, and none survives a material change. A bank can set its own windows, and the report says when it has.

**The same input and date give the same bytes.** There is no language model, no network call and no overall score.

## Limits

- The factors, the last change date and every record are typed in by the bank. The tool checks what they say and cannot tell whether they are true. Records do not name the version tested, so the tool compares dates only.
- Agent identity, delegation and signing are not assessed, and every report says so.
- It covers OCC Bulletin 2026-54 only. The OCC plans to update the framework, and [ADR 0006](docs/adr/0006-when-the-framework-changes.md) covers what happens then.
- It is new, and I am not aware of a bank using it yet. The rules are my own reading, and they would benefit from a review by someone in model risk or supervision.

## Where it fits

The Cyber Risk Institute's [Financial Services AI Risk Management Framework](https://cyberriskinstitute.org/artificial-intelligence-risk-management/) is broader. It has 230 control objectives with examples of evidence, and it is the better place to design a control program. This tool answers a narrower question: is the evidence for each system current, and is it dated after the last material change?

A spreadsheet answers that question too, until a system changes. The tool is free. The cost is the time to keep records current, which nobody has measured yet. Everything stays in text files you own, and nothing is left behind when you stop using it.

Related projects of mine: [ai-governance-framework](https://github.com/brianpelow/ai-governance-framework) sets out controls, [compliance-chaos-engineer](https://github.com/brianpelow/compliance-chaos-engineer) tests whether they catch a failure, and [code-compliance-auditor](https://github.com/brianpelow/code-compliance-auditor) grades this repository.

## More

[The plan](docs/plan.md) says who this is for, what 1.0 means and what would end the project. The [design records](docs/adr) explain each decision. [How this was built](docs/how-this-was-built.md) covers the AI assistance and what the reviews found. [SECURITY.md](SECURITY.md) has the threat model, and [CONTRIBUTING.md](CONTRIBUTING.md) the rules for changes. If you work in model risk, audit or supervision and disagree with a rule, please open an issue that names it. If you try it on one system, the [trial form](.github/ISSUE_TEMPLATE/trial.yml) asks for three numbers.

Apache-2.0
