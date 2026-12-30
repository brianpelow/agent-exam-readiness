# Report format

`--json` writes one object. This page describes `report_format` 1. A test fails when a field here and a field in the report differ.

## Versions

| Field | Changes when |
|---|---|
| `report_format` | A field is removed, renamed or changes meaning. New fields and new values do not change it, so ignore the ones you do not know |
| `rule_set` | A tier rule or an evidence rule changes, so the same input can give a different result |
| `edition` | The project moves to a newer edition of the OCC framework |

Compare two reports over time only when `rule_set` and `edition` match.

## Report

| Field | Meaning |
|---|---|
| `report_format`, `rule_set` | See above |
| `tool` | `name` and `version` |
| `framework` | `name`, `edition` and `link` |
| `limits` | What the report cannot say, as sentences |
| `institution`, `synthetic`, `as_of` | From the inventory, and the report date |
| `handling` | `confidential`, or `none` when the data is synthetic |
| `inputs` | The inventory, then each evidence file, as `file` and `sha256`. Source documents are not hashed |
| `freshness_months` | The windows used, as `tier_1` and `other` |
| `summary` | Counts, below |
| `systems` | One entry per system, worst first |

`summary` counts `systems`, `needing_attention`, `tier_conflicts`, `undecided` and `not_declared` by system, and `failed`, `missing`, `stale` and `thin` by record.

## System

| Field | Meaning |
|---|---|
| `id`, `name`, `kind`, `owner`, `purpose`, `last_material_change`, `factors` | From the inventory. `factors` holds `decision_consequence`, `reversibility`, `impact`, `autonomy`, `data_sensitivity`, `explainability` and `provenance` |
| `needs_attention` | True when anything is failed, missing, stale or thin, or the tier is in question |
| `bank_tier` | The bank's own tier, or null |
| `rules_tier` | The tier the rules give, or null when they cannot decide |
| `rules_range` | The strictest and loosest tier the rules allow |
| `rule` | The rule that decided, or null when none did |
| `decided_by` | The factors that rule used |
| `not_weighed` | Factors at their riskiest value that the tier profile does not mention |
| `blocked_by` | For an undecided system, the factors that kept each rule from matching, keyed by rule: `TIER-1`, `TIER-2A`, `TIER-2B`, `TIER-3`, `TIER-4` |
| `comparison` | `agree`, `bank_less_strict`, `bank_stricter`, `undecided`, `settled_by_bank` or `not_declared` |
| `needs_tier_decision` | True when a person must settle the tier |
| `checked_as_tier` | The tier whose evidence rules were applied |
| `components` | All 16, in the OCC's order |

## Component and evidence

Each component has `id`, `name`, `pillars`, `status`, `evidence` and `not_assessed`, which lists parts of the component the tool does not check. Its `status` is the worst among its evidence.

| Evidence field | Meaning |
|---|---|
| `kind` | The record kind in [rules.md](rules.md) |
| `status` | `failed`, `missing`, `stale`, `thin`, `ready`, `not_expected` or `not_applicable` |
| `reasons`, `notes` | Sentences. Reasons explain the status, and notes do not affect it. Do not parse them, because their wording can change at any time |
| `date`, `performed_by`, `source` | From the record that counted, or null |
| `source_check` | `link_not_opened`, `file_present`, `file_missing_or_empty`, or `none` when the record names no source. Null when there is no record |
| `expires_on` | The last day the record is inside its time window, or null. A material change can make it stale sooner, so read `status` as well |
