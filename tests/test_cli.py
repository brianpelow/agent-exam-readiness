from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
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
    assert captured.err == "Problem: systems[0].declared_tier: must be a whole number from 1 to 4\n"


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


def test_an_accented_name_prints_on_a_terminal_that_cannot_show_it(write):
    path = write(inventory(institution="Banco del R\u00edo"))
    done = subprocess.run(
        [sys.executable, "-m", "exam_readiness.cli", "validate", str(path)],
        capture_output=True,
        text=True,
        env=os.environ | {"PYTHONIOENCODING": "ascii"},
    )
    assert (done.returncode, done.stdout) == (0, "Valid: Banco del R\\xedo, 1 systems\n")


def test_validate_reads_the_evidence_files_too(write, capsys):
    write({"records": [{"kind": "vibes"}]}, "e.yaml")
    assert main(["validate", str(write(inventory(system(evidence="e.yaml"))))]) == 2
    assert "e.yaml records[0].kind" in capsys.readouterr().err


posix_shell = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX shell")


@posix_shell
def test_a_reader_that_closes_early_causes_no_traceback():
    tool = f"{sys.executable} -m exam_readiness.cli check {SYNTHETIC} --fail-on failed"
    command = f"set -o pipefail; {tool} | true"
    done = subprocess.run(["bash", "-c", command], capture_output=True, text=True)
    assert done.returncode == 1, "a closed pipe must not hide a tripped gate"
    assert "Traceback" not in done.stderr
    assert "BrokenPipe" not in done.stderr


def test_a_reader_that_closes_early_is_survived_on_every_system():
    command = [sys.executable, "-m", "exam_readiness.cli", "check", str(SYNTHETIC)]
    tool = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    tool.stdout.close()
    stderr = tool.stderr.read()
    tool.stderr.close()
    assert tool.wait() == 0
    assert "Traceback" not in stderr


@posix_shell
@pytest.mark.parametrize("command", ["check", "validate"])
@pytest.mark.parametrize("ending", [">&-", "| true", "> /dev/full"])
def test_losing_the_output_never_looks_like_a_tripped_gate(command, ending):
    if "full" in ending and not Path("/dev/full").exists():
        pytest.skip("needs /dev/full")
    line = f"set -o pipefail; {sys.executable} -m exam_readiness.cli {command} {SYNTHETIC} {ending}"
    done = subprocess.run(["bash", "-c", line], capture_output=True, text=True)
    assert done.returncode == 0
    assert "Traceback" not in done.stderr


@posix_shell
@pytest.mark.parametrize("ending", ["2>&-", "2> /dev/full"])
@pytest.mark.parametrize(
    ("command", "code"),
    [
        (f"check {SYNTHETIC} --as-of 2026-12-30 --fail-on failed --system writing-assistant", 0),
        (f"check {SYNTHETIC} --as-of 2026-12-30 --fail-on failed", 1),
        ("validate no-such-file.yaml", 2),
    ],
)
def test_losing_error_output_never_changes_the_exit_code(command, code, ending):
    if "full" in ending and not Path("/dev/full").exists():
        pytest.skip("needs /dev/full")
    line = f"{sys.executable} -m exam_readiness.cli {command} {ending}"
    assert subprocess.run(["bash", "-c", line], capture_output=True).returncode == code
