from __future__ import annotations

from itertools import product

from exam_readiness.inventory import FACTORS
from exam_readiness.tiers import SCORED, classify


def test_the_counts_published_in_adr_0003_are_true():
    results = [
        classify(dict(zip(SCORED, values, strict=True)))
        for values in product(*(FACTORS[name] for name in SCORED))
    ]
    undecided = [r for r in results if r.tier is None]
    assert (len(results), len(undecided)) == (720, 632)
    assert all((r.strictest, r.loosest) != (1, 4) for r in undecided)
