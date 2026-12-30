"""Time the largest inventory the tool accepts. CI fails when it takes too long."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

SAMPLE = Path(__file__).parent.parent / "examples" / "synthetic-bank"
SYSTEMS, LIMIT_SECONDS = 1000, 60


def main() -> int:
    inventory = yaml.safe_load((SAMPLE / "inventory.yaml").read_text(encoding="utf-8"))
    base = next(s for s in inventory["systems"] if s["id"] == "fraud-hold-agent")
    evidence = (SAMPLE / base["evidence"]).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        shutil.copytree(SAMPLE / "documents", folder / "documents")
        systems = []
        for number in range(SYSTEMS):
            (folder / f"e{number}.yaml").write_text(evidence, encoding="utf-8")
            systems.append(base | {"id": f"system-{number}", "evidence": f"e{number}.yaml"})
        text = json.dumps(inventory | {"systems": systems}, default=str)
        (folder / "inventory.yaml").write_text(text, encoding="utf-8")
        command = [sys.executable, "-m", "exam_readiness.cli", "check", "inventory.yaml"]
        command += ["--as-of", "2026-12-30", "--html", "r.html", "--json", "r.json"]
        start = time.monotonic()
        done = subprocess.run(command, cwd=folder, capture_output=True, text=True)
        if done.returncode:
            print(done.stderr[:2000])
            return 1
        seconds = time.monotonic() - start
        size = (folder / "r.html").stat().st_size / 1_000_000
    print(f"{SYSTEMS} systems: {seconds:.0f} seconds, {size:.0f} MB page (limit {LIMIT_SECONDS} s)")
    return int(seconds > LIMIT_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
