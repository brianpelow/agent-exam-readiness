from __future__ import annotations

import runpy
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_the_published_rules_match_the_code():
    script = runpy.run_path(str(ROOT / "scripts" / "build_rules_doc.py"))
    published = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    assert published == script["render"](), "run: uv run python scripts/build_rules_doc.py"
