# Changelog

A release that raises `rule_set` lists the results that change.

## [1.0.0rc2] - 2026-12-30

### Added
- `template` prints a blank inventory or evidence file, or writes it with `--out`
- `--system` limits the gate to named systems, and the gate names the systems it found
- The JSON report gives the framework edition, rule set, input hashes, how each source was checked and when each record expires
- Page one states the decisions needed, why each control failed and what expires within 90 days
- Notes for threats a security test leaves out and for a source shared by several records
- Exit code 3 for a bug

### Changed
- Reports that are not synthetic are marked confidential
- The report calls the `decision_rebuild` record a decision reconstruction test. The name in evidence files is the same

### Fixed
- The documented gate passed when a failed record was deleted. It now includes `missing` and `thin`, and the tool warns when `failed` is used without them
- Text in an inventory could reach some CI systems as a command
- A draft could follow a link planted in the output folder
- When the second report could not be written, the first had already been replaced

### Results that change
These changes came before the first full release, so `rule_set` stays at 1.
- A validation, security, adversarial, reconstruction or audit record performed by the system's owner is now `thin`
- A record with no date now counts beside dated ones, so it shows as `thin` instead of being ignored
- A tier the bank settled is judged by that tier's time limit, so a risk assessment 6 to 12 months old can now settle Tier 2, 3 or 4

## [1.0.0rc1] - 2026-12-30

### Added
- Inventory format, strict loader and `exam-readiness validate`
- Synthetic bank with six systems
- `exam-readiness check` with an executive HTML report, a JSON report and an optional CI gate
- Evidence records and checks for all 16 components of OCC Bulletin 2026-54
- Tier rules, and a tier range for systems no rule decides
