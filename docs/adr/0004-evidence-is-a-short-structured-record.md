# ADR 0004: Evidence is a short structured record

Status: accepted, 2026-12-30

## Context

A rule cannot judge whether a policy document is any good. A tool that only confirms a file exists certifies nothing about it. The OCC framework describes what an examiner may consider and publishes no evidence checklist.

## Decision

Each piece of evidence is a record with a few typed fields, a date, who performed it and a link to the source. The tool checks the record. It does not open links or judge documents, and the report says so.

Four gaps are kept apart because each needs a different response. A control that **failed** needs fixing. **Missing** evidence needs doing. **Stale** evidence needs repeating. A **thin** record needs completing.

A record with a wrong type or a misspelled field stops the run. A record with a field left out is a gap in the report.

A system is held to the stricter of the bank's tier and the strictest tier the rules allow. An undecided system that could be Tier 1 is therefore checked as Tier 1 until a person decides. The person decides by setting the bank's tier and recording a current risk assessment that gives the same tier. If that tier is inside the range, the question is settled and the system is held to the bank's tier. The report shows both tiers and changes neither.

When records conflict, the tool takes the reading that hides least. The latest record counts. On the same day, the worse one does. A failure stays until a later complete record replaces it, so a record that leaves something out cannot clear one. A record with no date always counts, because nothing shows it is older than the others. Blanking the date and result of a failed record therefore leaves a gap. Evidence that was not asked for can report a failure and nothing less, so a bank is never better off deleting it.

At Tier 4 only eight components are expected, because the framework ties scrutiny to consequence. Which eight is this project's choice. All 16 still appear.

| Component | Tier 4 | Why |
|---|---|---|
| 2.1 Purpose | yes | The tier rests on what the system may do |
| 2.2 Risk classification | yes | It records why Tier 4 is right |
| 2.3 Human controls | no | A person already starts and judges every use |
| 2.4 Governance | yes | Someone accountable agreed to run it |
| 2.5 Model risk | no | No decision rests on the output alone |
| 2.6 Data governance | yes | Tier 4 depends on the claim that it sees no sensitive data |
| 2.7 Privacy | yes | People can type in what they should not |
| 2.8 Compliance | no | The output takes no action and reaches no customer unreviewed |
| 2.9 Third party | yes | Vendor terms apply at any tier |
| 2.10 Resilience | no | Assumed: the work can continue without it. The tier rule does not check this, and the report names high impact when it applies |
| 2.11 Cybersecurity | yes | A low-risk tool can still be a way in |
| 2.12 Monitoring | no | A person sees each result |
| 2.13 Testing | no | The security test covers hostile input |
| 2.14 Auditability | no | There are no system decisions to rebuild |
| 2.15 Internal audit | no | Audit effort belongs with higher tiers |
| 2.16 Reporting | yes | A system missing from the inventory cannot be tiered |

## Consequences

Someone at the bank has to write the records, and could write a false one. The source link and the named performer are what a reviewer would use to check. The tool can show that evidence is incomplete. It cannot show that evidence is true.

The tool notices one kind of false independence. A record is thin when the system's owner approved it or performed its risk assessment, validation, security, adversarial, reconstruction or audit work. Roles are compared as text, so "Head of Credit" and "Credit Head" match and a different spelling does not.

One malformed evidence file stops the whole report, because a report that quietly left out a system would read as good news. In a shared repository, have each team run `exam-readiness validate` on its own change.
