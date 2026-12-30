# Contributing

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run python scripts/check_ascii.py
uv run python scripts/mutate.py tiers.py   # name the modules you changed
```

When a rule or a report changes on purpose, rebuild the generated files and read the difference:

```bash
uv run python scripts/build_rules_doc.py
uv run exam-readiness check examples/synthetic-bank/inventory.yaml --as-of 2026-12-30 \
  --html examples/synthetic-bank/reports/report.html \
  --json examples/synthetic-bank/reports/report.json
```

## Rules for changes

1. **Deterministic.** The same input and date give byte-identical output. No LLM, no network, and no clock below the command line.
2. **Declared.** Tier rules and evidence rules live in one table each. Changing one raises `RULE_SET` ([ADR 0006](docs/adr/0006-when-the-framework-changes.md)). Every rule has a stable ID, a test that makes it fire and a near miss that does not.
3. **Honest.** What the rules cannot decide is reported as undecided. What the tool does not check is reported as not assessed.
4. **Ours, not the OCC's.** The OCC publishes no scoring formula and no evidence checklist. Never word a rule as if it did.
5. **Synthetic only.** No real institution, system or person in examples or tests.
6. **ASCII only**, in code and documentation.

One logical change per commit, or the fixes from one review round. Every pull request gets a review by someone, or an agent, that did not write it. [AGENTS.md](AGENTS.md) has the steps. Decisions that change behavior get a record in `docs/adr/`.
