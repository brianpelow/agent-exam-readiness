"""The promises in AGENTS.md that code could quietly break: no network, one clock."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parent.parent / "src" / "exam_readiness"
ALLOWED = {
    *("argparse", "calendar", "collections", "contextlib", "dataclasses", "datetime", "hashlib"),
    *("html", "io", "json", "os", "pathlib", "re", "secrets", "signal", "stat", "sys", "traceback"),
    *("typing", "yaml", "__future__"),
}
CLOCKS = {"today", "now", "utcnow", "time", "monotonic"}


def tree(path: Path) -> list[ast.AST]:
    return list(ast.walk(ast.parse(path.read_text("utf-8"))))


@pytest.mark.parametrize("path", sorted(PACKAGE.glob("*.py")), ids=lambda path: path.name)
def test_a_module_imports_only_what_the_tool_needs(path):
    found = set()
    for node in tree(path):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.add(node.module.split(".")[0])
    assert found - ALLOWED == set()


def test_only_the_command_line_reads_the_clock():
    readers = {
        path.name
        for path in PACKAGE.glob("*.py")
        for node in tree(path)
        if isinstance(node, ast.Attribute) and node.attr in CLOCKS
    }
    assert readers == {"cli.py"}
