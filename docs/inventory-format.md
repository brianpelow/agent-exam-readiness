# Inventory format

One YAML file lists the systems. `examples/synthetic-bank/inventory.yaml` is a complete example. Unknown fields are errors.

| Field | Meaning |
|---|---|
| `format` | Always `1` |
| `institution` | Name shown in the report |
| `synthetic` | `true` when the data is made up. Otherwise the report is marked confidential |
| `freshness` | Optional. `tier_1_months` (default 6) and `other_months` (default 12), from 1 to 60 |
| `systems` | Up to 1,000 systems |

Each system has an `id`, `name`, `kind`, `owner`, `purpose`, `last_material_change` and seven `factors`.

- `kind` is `agent` for a system that can take actions or use tools, and `generative` for one that only produces content a person uses. It does not affect the tier.
- `last_material_change` (YYYY-MM-DD) is the last change that could alter how the system behaves or what it can reach: a new model or version, a new tool, a wider permission, a new data source or a new use. Use the bank's own definition where it has one. Before a release, use the day the release candidate was fixed and before its tests began. For a system that has not changed, give the date it went live. Evidence dated earlier is stale.

`declared_tier` is the bank's own tier, 1 to 4, and may be left out. `evidence` is the path of the system's evidence file, relative to the inventory, and may be left out when there is none.

## Factors

The OCC names the factors. The words below and their order, riskiest first, are this project's. When two values seem to fit, choose the riskier one.

**decision_consequence**
- `direct_action`: acts, or makes a final decision, with no person deciding first. Real-time credit decisioning belongs here.
- `high_weight_decision_support`: a person decides, and the output usually settles it.
- `decision_support`: a person decides, and the output is one input among several.
- `information_only`: no business decision depends on it.

**reversibility**
- `irreversible`: the effect cannot be undone.
- `partly_reversible`: some effects remain, or undoing it takes real effort.
- `reversible`: an error can be caught and undone before harm.

**impact**: the harm to customers or the bank from one realistic failure, `high`, `moderate` or `low`.

**autonomy**
- `autonomous`: no person is involved while it runs.
- `partly_autonomous`: it acts alone on some cases and refers others.
- `human_on_the_loop`: a person watches in real time and can step in.
- `human_in_the_loop`: a person must approve each output before it is used.
- `human_controlled`: a person starts each use and decides what to do with the result.

**data_sensitivity**
- `customer_or_financial`: customer, account or transaction data.
- `confidential`: other data the bank restricts.
- `limited`: internal data with little sensitivity.
- `none`: no bank data, and people are told not to type customer or account data into it. If they may, choose `customer_or_financial`.

**explainability**: whether an output can be traced to a reason, `not_traceable`, `partly_traceable` or `traceable`. Reported only. No OCC tier profile mentions it.

**provenance**: `vendor_service`, `fine_tuned_third_party` or `in_house`. Reported, and does not move the tier.

## Evidence files

An evidence file holds a list called `records`. It may also state `format: 1`, which a later format will require. [rules.md](rules.md) lists every kind of record, its fields and what each one means. Local `source` paths start from the inventory's folder, not from the evidence file. `exam-readiness validate` checks the format of the inventory and every evidence file.

```yaml
records:
  - kind: shutdown_test
    date: 2026-10-12
    performed_by: Technology Resilience
    source: https://example.com/bank/shutdown-test
    result: pass
    seconds_to_stop: 12
```
