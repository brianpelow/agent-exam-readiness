from __future__ import annotations

import datetime as dt

from conftest import assess_file, inventory, system
from evidence_samples import FIELDS

from exam_readiness.cli import main
from exam_readiness.inventory import FACTORS


def test_the_blank_evidence_file_loads_and_every_record_is_incomplete(write, capsys):
    assert main(["template", "evidence"]) == 0
    write(capsys.readouterr().out, "e.yaml")
    factors = {"provenance": "vendor_service"}
    path = write(inventory(system(evidence="e.yaml", factors=factors)))
    (result,) = assess_file(path, dt.date(2026, 12, 30)).systems
    items = {i.kind: i.status for c in result.components for i in c.items}
    assert items == dict.fromkeys(FIELDS, "thin")


def test_the_blank_inventory_names_every_factor_and_value(capsys):
    main(["template", "inventory"])
    text = capsys.readouterr().out
    for factor, values in FACTORS.items():
        assert f"      # {', '.join(values)}\n      {factor}:" in text


def test_the_blank_inventory_is_refused_until_it_is_filled_in(write, capsys):
    main(["template", "inventory"])
    path = write(capsys.readouterr().out)
    assert main(["validate", str(path)]) == 2
    assert "systems[0].factors.autonomy: required" in capsys.readouterr().err


def test_each_blank_record_says_when_it_applies_and_what_to_enter(capsys):
    main(["template", "evidence"])
    lines = capsys.readouterr().out.splitlines()
    assert "  # 2.4 Governance and accountability." in lines
    assert "  # 2.9 Third-party and vendor risk. Vendor systems only." in lines
    assert "  # 2.5 Model risk management extensions. Not asked for at Tier 4." in lines
    assert "    # number: time from the stop order to the last action" in lines
    assert "    # number, at least 1: hostile or unusual cases tried" in lines
    assert "    # list: data the system reads" in lines
    needed = "list, must include prompt_injection and excessive_permissions"
    assert f"    # {needed}: attacks that were tried" in lines


def test_a_template_can_be_written_to_a_new_file_only(tmp_path, capsys):
    out = tmp_path / "e.yaml"
    assert main(["template", "evidence", "--out", str(out)]) == 0
    main(["template", "evidence"])
    assert out.read_text("utf-8") == capsys.readouterr().out
    out.write_text("mine")
    assert main(["template", "evidence", "--out", str(out)]) == 2
    assert out.read_text() == "mine"
    assert main(["template", "evidence", "--out", str(tmp_path / "none" / "e.yaml")]) == 2
