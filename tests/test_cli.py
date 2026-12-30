from __future__ import annotations

from pathlib import Path

from conftest import inventory, system

from exam_readiness.cli import main

SYNTHETIC = Path(__file__).parent.parent / "examples" / "synthetic-bank" / "inventory.yaml"


def test_validate_accepts_the_synthetic_bank(capsys):
    assert main(["validate", str(SYNTHETIC)]) == 0
    assert "6 systems" in capsys.readouterr().out


def test_validate_lists_problems_and_exits_2(write, capsys):
    path = write(inventory(system(declared_tier=9)))
    assert main(["validate", str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "systems[0].declared_tier" in captured.err


def test_a_hostile_field_name_cannot_forge_output(write, capsys):
    path = write('format: 1\n"x\\nValid: Other": 1\n')
    assert main(["validate", str(path)]) == 2
    lines = capsys.readouterr().err.splitlines()
    assert not any(line.startswith("Valid") for line in lines)


def test_a_flood_of_problems_is_cut_short(write, capsys):
    assert main(["validate", str(write(inventory(systems=[1] * 60)))]) == 2
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 51
    assert lines[-1] == "and 10 more problems"
