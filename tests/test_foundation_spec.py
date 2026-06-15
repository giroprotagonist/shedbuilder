"""Tests for concrete contractor foundation specification."""

import pytest

from bom import build_bom
from foundation_spec import (
    compute_anchor_bolt_schedule,
    compute_foundation_spec,
    format_foundation_spec_markdown,
    format_foundation_spec_plain,
    synthetic_fiber_bom_description,
)
from geometry import calculate_shed_geometry
from presets import apply_preset


@pytest.fixture
def portland_config():
    return apply_preset("Portland 16×12 Lean-To DIY")


def test_foundation_spec_portland(portland_config):
    spec = compute_foundation_spec(portland_config)
    md = format_foundation_spec_markdown(portland_config)
    plain = format_foundation_spec_plain(portland_config)

    assert spec["width_ft"] == 16
    assert spec["length_ft"] == 12
    assert spec["total_pour_length_ft"] == 16
    assert spec["slab_thickness_in"] == 6
    assert spec["step_down_in"] == 2.0
    assert spec["j_bolt_count"] == 15
    assert spec["total_pour_sqft"] == 256
    assert spec["fiber_dosage_lb_per_cu_yd"] == 1.5
    assert spec["include_fiber"] is True
    assert spec["concrete_cuyd_with_waste"] > 4.0

    elements = calculate_shed_geometry(portland_config)
    geom_bolts = sum(1 for el in elements if "J-Bolt" in el.get("name", ""))
    assert spec["j_bolt_count"] == geom_bolts

    assert "16" in md
    assert "12" in md
    assert '6"' in md or "6\"" in md
    assert "2" in md and "step" in md.lower()
    assert str(spec["j_bolt_count"]) in md
    assert "negative Y" in md
    assert "microfiber" in md.lower()
    assert "Fibermesh" in md
    assert "rebar" not in md.lower()
    assert "welded wire" not in md.lower()

    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    rebar_rows = [
        i for i in bom
        if "rebar" in i["Item Description"].lower()
    ]
    assert not rebar_rows

    fiber_line = next(
        i for i in bom
        if synthetic_fiber_bom_description() in i["Item Description"]
    )
    assert fiber_line["Qty"] == spec["concrete_cuyd_ordered"]
    assert fiber_line["Unit Cost"] == portland_config.prices.price_fiber_per_cu_yd

    assert "16" in plain
    assert "12" in plain
    assert "microfiber" in plain.lower()
    assert "rebar" not in plain.lower()
    assert spec["j_bolt_count"] == len(compute_anchor_bolt_schedule(portland_config))


def test_foundation_spec_non_slab():
    cfg = apply_preset("8×8 Minimal Cuts")
    md = format_foundation_spec_markdown(cfg)
    assert "Wooden Platform" in md or "skids" in md.lower() or "Wooden" in md
