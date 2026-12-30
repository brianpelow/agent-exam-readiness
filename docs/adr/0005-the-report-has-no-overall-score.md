# ADR 0005: The report has no overall score

Status: accepted, 2026-12-30

## Context

An executive will ask for one number. A single score would hide which control failed, invite people to manage the number, and look like a rating from the OCC, which gives none.

## Decision

The first page lists the systems that need attention, worst first, and names the evidence behind each gap. Systems with a failed control, a tier conflict, or a Tier 1 rating and no current shutdown test come first. The last group is there because nothing shows those systems can be stopped, which is a decision for the reader and not only a missing record. Within each group they sort by the tier they are held to, then by failed, missing, stale and thin counts, then by ID. The page states the order.

The same page states what the report cannot say. The HTML is one file with no scripts and nothing to fetch, so it can be printed or attached.

The JSON report carries the same results for other tools. `--fail-on` turns named findings into exit code 1. It is off by default, because a first run on a real inventory will find gaps, and a gate that always fails teaches people to bypass it.

| Exit code | Meaning |
|---|---|
| 0 | The assessment ran. Gaps may exist |
| 1 | `--fail-on` was given and a named finding was present |
| 2 | The input or an option was refused, or a report could not be written. No report changes |
| 3 | A bug in the tool. It prints the error and asks for a report |

## Consequences

Comparing two banks, or one bank over time, takes reading and not subtraction. The committed sample reports fail the build when any output changes, so every change to the report is a deliberate one.
