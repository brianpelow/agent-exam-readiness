# Contributing

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run python scripts/check_ascii.py
```

## Rules for changes

1. **Deterministic.** The same input and date give byte-identical output. No LLM, no network, and no clock below the command line.
2. **Declared.** Tier rules and evidence rules live in one table each. Every rule has a stable ID, a test that makes it fire and a near miss that does not.
3. **Honest.** What the rules cannot decide is reported as undecided. What the tool does not check is reported as not assessed.
4. **Ours, not the OCC's.** The OCC publishes no scoring formula and no evidence checklist. Never word a rule as if it did.
5. **Synthetic only.** No real institution, system or person in examples or tests.
6. **ASCII only**, in code and documentation.

One logical change per commit. Decisions that change behavior get a record in `docs/adr/`.
