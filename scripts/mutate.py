"""Find conditions no test protects.

Forces each condition, and each part of an and/or, to True, then False, and runs the tests
each time.
A version that still passes is a survivor. Survivors judged harmless are listed in
tests/surviving_mutants.txt. Any other survivor fails the run.
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent.parent
PACKAGE = Path("src") / "exam_readiness"
KNOWN = ROOT / "tests" / "surviving_mutants.txt"
SKIP = shutil.ignore_patterns(".venv", ".git", "out", "__pycache__", ".*_cache")


def conditions(tree: ast.AST) -> Iterator[ast.expr]:
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.IfExp)):
            yield node.test
        elif isinstance(node, ast.comprehension):
            yield from node.ifs
        elif isinstance(node, ast.BoolOp):
            yield from node.values
        elif isinstance(node, ast.match_case) and node.guard:
            yield node.guard


def mutants(name: str) -> Iterator[tuple[str, str]]:
    """A label and the changed source for each forced condition."""
    text = (ROOT / PACKAGE / name).read_text(encoding="utf-8")
    raw, starts = text.encode(), [0]
    for line in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    for found in conditions(ast.parse(text)):
        begin = starts[found.lineno - 1] + found.col_offset
        end = starts[found.end_lineno - 1] + found.end_col_offset
        condition = " ".join(raw[begin:end].decode().split())
        for forced in ("True", "False"):
            changed = raw[:begin] + forced.encode() + raw[end:]
            yield f"{name} | {condition} | {forced}", changed.decode()


def survives(name: str, source: str) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "repo"
        shutil.copytree(ROOT, copy, ignore=SKIP)
        (copy / PACKAGE / name).write_text(source, encoding="utf-8", newline="\n")
        command = [sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"]
        environment = os.environ | {"PYTHONPATH": str(copy / "src")}
        try:
            done = subprocess.run(
                command, cwd=copy, env=environment, capture_output=True, timeout=120
            )
        except subprocess.TimeoutExpired:
            return False
        return done.returncode == 0


def main(arguments: list[str]) -> int:
    """Arguments are module names, and a share such as 1/4 to run one part of the work."""
    names = [name for name in arguments if "/" not in name]
    part, parts = map(int, next((a for a in arguments if "/" in a), "1/1").split("/"))
    modules = names or sorted(path.name for path in (ROOT / PACKAGE).glob("*.py"))
    unchanged = (ROOT / PACKAGE / modules[0]).read_text(encoding="utf-8")
    if not survives(modules[0], unchanged):
        print("The tests fail on unchanged code, so no result can be trusted")
        return 2
    jobs = [(name, *mutant) for name in modules for mutant in mutants(name)]
    jobs = jobs[part - 1 :: parts]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        alive = list(pool.map(lambda job: survives(job[0], job[2]), jobs))
    found = {job[1] for job, lived in zip(jobs, alive, strict=True) if lived}
    known = {
        line for line in KNOWN.read_text(encoding="utf-8").splitlines() if not line.startswith("#")
    }
    for label in sorted(found - known):
        print(f"No test protects: {label}")
    in_scope = known & {job[1] for job in jobs}
    for label in sorted(in_scope - found):
        print(f"Now caught, so remove it from the list: {label}")
    print(f"{len(jobs)} versions tried, {len(found)} survived, {len(found - known)} unexpected")
    return int(found - known != set())


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
