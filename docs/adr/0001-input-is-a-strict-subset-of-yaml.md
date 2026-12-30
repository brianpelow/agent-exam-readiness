# ADR 0001: Input is a strict subset of YAML

Status: accepted, 2026-12-30

## Context

People will write the inventory by hand, and the report will influence decisions about real risk. Ordinary YAML has features that change meaning quietly. The last of two repeated keys wins. A merge key can add a field nobody sees. An unquoted date that does not exist fails without saying which field was wrong. The independent review of the first batch hid a second risk tier behind a merge key.

## Decision

The reader refuses aliases, merge keys, explicit tags and repeated keys. Dates stay text until the field that needs one checks it. An unknown field is an error, because a misspelled field name would otherwise be ignored. Every problem in a file is reported in one pass with its location.

Factor values are fixed words on a scale from riskiest to least risky. The words are this project's. Evidence windows are whole months from 1 to 60.

## Consequences

Some valid YAML is refused. In exchange, what a person reads in the file is what the tool assesses.
