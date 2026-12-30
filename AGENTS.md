# Instructions for coding agents

Read [docs/contract.md](docs/contract.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before changing anything. The contract decides what this tool does. The records in [docs/adr](docs/adr) say why.

## Commands

```bash
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run python scripts/check_ascii.py
uv run python scripts/mutate.py tiers.py     # one module, about a minute
```

## Where things are

| To change | Edit | Then |
|---|---|---|
| A tier rule | `RULES` in `src/exam_readiness/tiers.py` | Raise `RULE_SET`, follow ADR 0006 |
| An evidence rule | `COMPONENTS` in `components.py`, or `CROSS_CHECKS` in `assess.py` | Raise `RULE_SET`, follow ADR 0006 |
| Wording on the page | `wording.py`, then `report_html.py` | Rebuild the sample reports |
| A JSON field | `report_json.py` | Update `docs/report-format.md` |

## Never

- Add a language model, a network call or a clock below the command line.
- Weaken, skip or delete a test to get a pass.
- Word a rule as if the OCC wrote it, or claim compliance.
- Use a real institution, system or person.
- Add checks for agent identity, delegation or signing. They are out of scope and reported as not assessed.
- Tag, publish or announce a release.

## Before a merge

1. CI is green.
2. An agent that did not write the change reviews it against [docs/contract.md](docs/contract.md) and tries to break it. Give it the change and the contract, and leave out your own reasoning.
3. The findings are in the pull request, each one fixed with a test or left open with a reason.

A change to the contract, the plan or a claim in the README also needs the owner.

Write the failing test first. Stop and report if two attempts at the same problem fail.
