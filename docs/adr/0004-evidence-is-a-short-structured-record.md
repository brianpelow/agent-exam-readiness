# ADR 0004: Evidence is a short structured record

Status: accepted, 2026-12-30

## Context

A rule cannot judge whether a policy document is any good. A tool that only confirms a file exists certifies nothing about it. The OCC framework describes what an examiner may consider and publishes no evidence checklist.

## Decision

Each piece of evidence is a record with a few typed fields, a date, who performed it and a link to the source. The tool checks the record. It does not open links or judge documents, and the report says so.

Four gaps are kept apart because each needs a different response. A control that **failed** needs fixing. **Missing** evidence needs doing. **Stale** evidence needs repeating. A **thin** record needs completing.

A record with a wrong type or a misspelled field stops the run. A record with a field left out is a gap in the report.

A system is held to the stricter of the bank's tier and the strictest tier the rules allow. An undecided system that could be Tier 1 is therefore checked as Tier 1 until a person decides. The person decides by setting the bank's tier and recording a current risk assessment that gives the same tier. If that tier is inside the range, the question is settled and the system is held to the bank's tier. The report shows both tiers and changes neither.

When records conflict, the tool takes the reading that hides least. The latest record counts. On the same day, the worse one does. A failure stays until a later complete record replaces it, so a record that leaves something out cannot clear one. A failure with no date always counts, because nothing shows it is older than a pass. Evidence that was not asked for can report a failure and nothing less, so a bank is never better off deleting it.

At Tier 4 only eight components are expected, because the framework ties scrutiny to consequence. Which eight is this project's choice. All 16 still appear.

## Consequences

Someone at the bank has to write the records, and could write a false one. The source link and the named performer are what a reviewer would use to check. The tool can show that evidence is incomplete. It cannot show that evidence is true.
