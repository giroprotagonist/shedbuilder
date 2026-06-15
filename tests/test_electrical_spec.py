"""Tests for electrical rough-in specification."""

from electrical_spec import (
    compute_electrical_spec,
    format_electrical_spec_markdown,
    format_electrical_spec_plain,
)
from presets import apply_preset


def test_electrical_spec_portland():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    spec = compute_electrical_spec(cfg)
    md = format_electrical_spec_markdown(cfg)
    plain = format_electrical_spec_plain(cfg)

    assert spec["include_electrical"] is True
    assert spec["service_amps"] == 60
    assert spec["feeder_wire_ft"] > spec["feeder_distance_ft"]
    assert spec["gfci_required"] is True
    assert spec["ground_rod_required"] is True

    assert "6/3 UF-B" in md
    assert "GFCI" in md
    assert "Inspection" in md
    assert "engineering stamp" in md.lower()
    assert "60" in plain
    assert "Subpanel" in md or "subpanel" in md.lower()


def test_electrical_spec_disabled():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    cfg.include_electrical = False
    md = format_electrical_spec_markdown(cfg)
    assert "Not Included" in md
