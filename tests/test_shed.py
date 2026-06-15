"""Tests for parametric shed builder core logic."""

import pytest

from bom import (
    build_bom,
    category_cost_totals,
    count_excluded_bom_items,
    foundation_full_total,
    is_bom_item_included,
    is_slab_adjacent_item,
    sum_bom_total,
)
from config import PriceConfig, ShedConfig
from cuts import get_raw_cut_list
from geometry import (
    FURNITURE_CATEGORIES,
    _box_extents,
    calculate_shed_geometry,
    get_bolt_offsets,
    get_floor_z,
    get_interior_bounds,
)
from presets import apply_preset
from siding_layout import (
    SHEET_H,
    SHEET_W,
    _column_spans,
    _height_at_y,
    build_siding_panels,
    compute_siding_layouts,
    panel_seam_lines_from_quad,
    total_siding_pieces,
)


@pytest.fixture
def portland_config() -> ShedConfig:
    return apply_preset("Portland 16×12 Lean-To DIY")


def test_stud_and_plate_counts_16x12_lean_to(portland_config):
    elements = calculate_shed_geometry(portland_config)
    studs = sum(
        1 for e in elements
        if "Stud" in e["name"] and "Cripple" not in e["name"] and "Backer" not in e["name"]
    )
    plates = sum(1 for e in elements if "Plate" in e["name"])
    assert studs == 48
    assert plates == 15


def test_jbolt_spacing_rules():
    assert get_bolt_offsets(10.0) == []
    assert get_bolt_offsets(18.0) == [9.0]
    offsets = get_bolt_offsets(185.0)  # 16' sole plate minus corners (~W-7)
    assert offsets[0] == 12.0
    assert offsets[-1] == pytest.approx(185.0 - 12.0)
    assert all(offsets[i] < offsets[i + 1] for i in range(len(offsets) - 1))
    gaps = [offsets[i + 1] - offsets[i] for i in range(len(offsets) - 1)]
    assert max(gaps) <= 72.0 + 0.01


def test_bom_sum_equals_total(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    assert sum_bom_total(bom) == pytest.approx(sum(item["Total Cost"] for item in bom))


def test_sum_bom_total_respects_category_exclusion(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    full = sum_bom_total(bom, portland_config.prices)
    prices = PriceConfig(**{**portland_config.prices.__dict__, "include_logistics": False})
    reduced = sum_bom_total(bom, prices)
    logistics_only = category_cost_totals(bom, portland_config.prices)["Logistics"]
    assert reduced == pytest.approx(full - logistics_only)
    assert reduced < full


def test_sum_bom_total_respects_line_item_exclusion(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    target = bom[0]
    key = target["Item ID"]
    line_includes = {key: False}
    full = sum_bom_total(bom, portland_config.prices)
    reduced = sum_bom_total(bom, portland_config.prices, line_includes)
    assert reduced == pytest.approx(full - float(target["Total Cost"]))
    assert count_excluded_bom_items(bom, portland_config.prices, line_includes) == 1


def test_category_cost_totals_zero_when_excluded(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    prices = PriceConfig(**{**portland_config.prices.__dict__, "include_framing": False})
    totals = category_cost_totals(bom, prices)
    assert totals["Framing"] == 0.0
    assert totals["Foundation"] > 0.0


def test_foundation_full_includes_slab_adjacent_items(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    adjacent = [item for item in bom if is_slab_adjacent_item(item)]
    assert adjacent, "Expected slab-adjacent BOM rows for Portland preset"
    base = category_cost_totals(bom, portland_config.prices)["Foundation"]
    full = foundation_full_total(bom, portland_config.prices)
    adjacent_sum = sum(float(i["Total Cost"]) for i in adjacent)
    assert full == pytest.approx(base + adjacent_sum)


def test_foundation_labor_respects_include_diy_labor(portland_config):
    cfg = portland_config
    cfg.prices.include_diy_labor = True
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    labor = next(i for i in bom if i["Category"] == "Foundation Labor")
    prices_with_labor = cfg.prices
    prices_without_labor = PriceConfig(**{**cfg.prices.__dict__, "include_diy_labor": False})
    assert is_bom_item_included(labor, prices_without_labor) is False
    with_labor = category_cost_totals(bom, prices_with_labor)["Foundation"]
    without_labor = category_cost_totals(bom, prices_without_labor)["Foundation"]
    assert without_labor < with_labor


def test_is_bom_item_included_combines_category_and_line_flags(portland_config):
    elements = calculate_shed_geometry(portland_config)
    bom, _meta = build_bom(portland_config, elements)
    item = next(i for i in bom if i["Category"] == "Logistics & Tooling")
    key = item["Item ID"]
    prices = PriceConfig(**{**portland_config.prices.__dict__, "include_logistics": True})
    assert is_bom_item_included(item, prices, {key: False}) is False
    assert is_bom_item_included(item, prices, {key: True}) is True
    prices_off = PriceConfig(**{**portland_config.prices.__dict__, "include_logistics": False})
    assert is_bom_item_included(item, prices_off, {key: True}) is False


def test_header_span_sanity(portland_config):
    cfg = portland_config
    door_span = cfg.header_span_in(cfg.door_width)
    assert door_span == cfg.door_width + 5.0
    assert door_span < cfg.W - 7.0
    win_span = cfg.header_span_in(cfg.window_width)
    assert win_span < cfg.L


def test_floor_joist_spacing_uses_stud_spacing():
    cfg = apply_preset("8×8 Minimal Cuts")
    cfg.stud_spacing_in = 24
    elements = calculate_shed_geometry(cfg)
    joists = [e for e in elements if e["name"] == "Floor Joist"]
    assert len(joists) >= 2
    ys = sorted(e["y"] for e in joists)
    if len(ys) >= 2:
        spacing = ys[1] - ys[0]
        assert spacing == pytest.approx(24.0, abs=1.0)


def test_door_slider_max_is_shed_width(portland_config):
    assert portland_config.W == 16 * 12
    ok, _ = portland_config.door_validation()
    assert ok


def test_soffit_elements_when_enabled(portland_config):
    cfg = portland_config
    cfg.enclosed_eaves = True
    elements = calculate_shed_geometry(cfg)
    soffits = [e for e in elements if e["cat"] == "Soffit"]
    assert len(soffits) > 4  # narrow 12" strips, not monolithic blocks
    front_strips = [e for e in soffits if e["name"].startswith("Front Soffit")]
    assert len(front_strips) >= 10
    front = front_strips[0]
    assert front["p1"][1] == 0.0
    assert front["type"] == "quad"
    left_strips = [e for e in soffits if e["name"].startswith("Left Soffit")]
    assert len(left_strips) >= 10
    left = left_strips[0]
    assert left["p1"][0] == 0.0
    assert all(s["color"] == "#E8E4DF" for s in soffits)
    strip_widths = [
        abs(s["p2"][0] - s["p1"][0]) or abs(s["p2"][1] - s["p1"][1])
        for s in front_strips
    ]
    assert max(strip_widths) <= 12.01


def test_get_raw_cut_list_skips_non_lumber(portland_config):
    cfg = portland_config
    cfg.enclosed_eaves = True
    elements = calculate_shed_geometry(cfg)
    cuts = get_raw_cut_list(elements, cfg.roof_style)
    assert cuts
    assert all(c["size"] in {"2x4", "2x4 PT", "2x6", "4x4"} for c in cuts)
    assert not any("Soffit" in c["name"] or "Siding" in c["name"] for c in cuts)


def test_portland_pt_sole_plates_in_cut_list_and_bom(portland_config):
    """Concrete slab preset: 5 PT sole plates → cut list, BOM, and slab-adjacent total."""
    elements = calculate_shed_geometry(portland_config)
    pt_sole_plates = [
        e for e in elements
        if "Sole Plate" in e["name"] and e.get("size") == "2x4 PT"
    ]
    assert len(pt_sole_plates) == 5

    cuts = get_raw_cut_list(elements, portland_config.roof_style)
    pt_cuts = [c for c in cuts if c["size"] == "2x4 PT" and "Sole Plate" in c["name"]]
    assert len(pt_cuts) == 5

    bom, meta = build_bom(portland_config, elements)
    pt_bom = [
        i for i in bom
        if i["Category"] == "Framing Lumber" and "(Treated PT)" in i["Item Description"]
    ]
    assert pt_bom, "Expected PT framing lumber BOM rows"
    assert sum(i["Qty"] for i in pt_bom) >= 1
    assert meta["lumber_counts"].get("2x4 PT", 0) >= 1

    jbolts = sum(1 for e in elements if "J-Bolt" in e.get("name", ""))
    assert jbolts == 15

    siding = [e for e in elements if e["cat"] == "Siding"]
    assert len(siding) == 30

    loft = [e for e in elements if "Loft" in e.get("name", "") or "Ladder" in e.get("name", "")]
    assert not loft

    assert sum_bom_total(bom) == pytest.approx(sum(item["Total Cost"] for item in bom))

    from foundation_spec import synthetic_fiber_bom_description

    fiber_rows = [
        i for i in bom
        if synthetic_fiber_bom_description() in i["Item Description"]
    ]
    assert len(fiber_rows) == 1
    assert fiber_rows[0]["Qty"] == pytest.approx(5.5, abs=0.5)


def test_build_bom_with_enclosed_eaves(portland_config):
    cfg = portland_config
    cfg.enclosed_eaves = True
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    assert bom


def test_get_raw_cut_list_gable_workshop_preset():
    cfg = apply_preset("12×16 Gable Workshop")
    elements = calculate_shed_geometry(cfg)
    cuts = get_raw_cut_list(elements, cfg.roof_style)
    assert len(cuts) > 0


def test_lean_to_siding_panel_count_matches_layout(portland_config):
    cfg = portland_config
    layouts = compute_siding_layouts(cfg)
    elements = calculate_shed_geometry(cfg)
    siding_quads = [
        e for e in elements
        if e["cat"] == "Siding" and e.get("type") == "quad"
    ]
    assert len(siding_quads) == total_siding_pieces(layouts)
    assert total_siding_pieces(layouts) == 30

    front = next(l for l in layouts if l.wall_name == "Front Wall")
    back = next(l for l in layouts if l.wall_name == "Back Wall")
    left = next(l for l in layouts if l.wall_name == "Left Wall")
    right = next(l for l in layouts if l.wall_name == "Right Wall")

    assert len(_column_spans(front.wall_width_in)) == 4
    assert len(_column_spans(back.wall_width_in)) == 4
    assert len(_column_spans(left.wall_width_in)) == 3
    assert len(_column_spans(right.wall_width_in)) == 3

    assert front.total_pieces == 10
    assert back.total_pieces == 4
    assert left.total_pieces == 10
    assert right.total_pieces == 6

    for layout in layouts:
        for cut in layout.cuts:
            assert cut.width_in <= SHEET_W + 0.01
            assert cut.height_in <= SHEET_H + 0.01


def test_door_opening_creates_extra_siding_segments():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    layouts = compute_siding_layouts(cfg)
    front = next(l for l in layouts if l.wall_name == "Front Wall")
    elements = calculate_shed_geometry(cfg)
    front_quads = [
        e for e in elements
        if e["cat"] == "Siding" and e.get("type") == "quad" and e["name"].startswith("Front Wall")
    ]

    ro_w = cfg.door_width + 2.0
    d_left = cfg.door_offset - ro_w / 2.0
    d_right = cfg.door_offset + ro_w / 2.0
    ro_h = cfg.door_height + 2.0

    below_door = [c for c in front.cuts if c.z0 < ro_h - 0.1]
    assert len(below_door) >= 3
    for cut in below_door:
        spans_door = cut.span0 < d_right - 0.1 and cut.span1 > d_left + 0.1
        assert not spans_door, "Siding panel should not cover door opening"

    top_course = [c for c in front.cuts if c.z0 >= 96.0 - 0.1]
    assert len(top_course) == 4
    assert all(c.width_in == pytest.approx(48.0) for c in top_course)
    assert all(c.height_in == pytest.approx(48.0) for c in top_course)
    assert len(front_quads) == front.total_pieces


def test_finished_siding_uses_48in_modules(portland_config):
    """Front 16ft wall must show >=4 vertical panel columns, each <=48\" wide."""
    cfg = portland_config
    panels = build_siding_panels(cfg)
    front = [p for p in panels if p["name"].startswith("Front Wall") and p.get("type") == "quad"]
    assert len(front) >= 4

    widths = [abs(p["p2"][0] - p["p1"][0]) for p in front]
    assert max(widths) <= 48.01

    for panel in front:
        assert "panel_seam_lines" in panel
        assert len(panel["panel_seam_lines"]) == 4

    elements = calculate_shed_geometry(cfg)
    geom_front = [
        e for e in elements
        if e["cat"] == "Siding" and e.get("type") == "quad" and e["name"].startswith("Front Wall")
    ]
    assert len(geom_front) == len(front)
    geom_widths = [abs(e["p2"][0] - e["p1"][0]) for e in geom_front]
    assert max(geom_widths) <= 48.01


def _wall_span_axis(panel: dict, wall: str) -> int:
    """Index of wall-span coordinate in quad corners (0=x, 1=y)."""
    if wall in ("Left Wall", "Right Wall"):
        return 1
    return 0


def _panel_span_bounds(panel: dict, wall: str) -> tuple[float, float]:
    axis = _wall_span_axis(panel, wall)
    coords = [panel["p1"][axis], panel["p2"][axis], panel["p3"][axis], panel["p4"][axis]]
    return min(coords), max(coords)


def test_siding_quads_abut_flush_at_column_seams(portland_config):
    """Layout cuts that share a span edge produce quads with the same coordinate."""
    cfg = portland_config
    layouts = compute_siding_layouts(cfg)
    panels = build_siding_panels(cfg, layouts)
    wall = "Left Wall"

    def panel_for(cut_label: str) -> dict:
        prefix = f"{wall} Siding {cut_label} "
        return next(p for p in panels if p["name"].startswith(prefix))

    for layout in layouts:
        if layout.wall_name != wall:
            continue
        cuts = layout.cuts
        for a, b in zip(cuts, cuts):
            if a is b:
                continue
            if a.z0 != b.z0:
                continue
            if abs(a.span1 - b.span0) < 0.02 or abs(b.span1 - a.span0) < 0.02:
                pa, pb = panel_for(a.label), panel_for(b.label)
                _, a_hi = _panel_span_bounds(pa, wall)
                b_lo, _ = _panel_span_bounds(pb, wall)
                if abs(a.span1 - b.span0) < 0.02:
                    assert a_hi == pytest.approx(b_lo, abs=0.02)
                else:
                    _, b_hi = _panel_span_bounds(pb, wall)
                    a_lo, _ = _panel_span_bounds(pa, wall)
                    assert b_hi == pytest.approx(a_lo, abs=0.02)


def test_left_wall_uses_96in_courses_not_single_tall_panel(portland_config):
    """12' lean-to side wall: multiple courses, none taller than 96\" module."""
    cfg = portland_config
    layouts = compute_siding_layouts(cfg)
    left = next(l for l in layouts if l.wall_name == "Left Wall")
    assert len(_column_spans(left.wall_width_in)) == 3
    assert any(c.z0 >= SHEET_H - 0.1 for c in left.cuts)
    for cut in left.cuts:
        assert cut.height_in <= SHEET_H + 0.01
    tall = [c for c in left.cuts if c.z0 < 0.1 and c.height_in > SHEET_H + 0.5]
    assert not tall


def test_window_adjacent_cuts_share_opening_edges(portland_config):
    """Panels beside the window meet cutout x0/x1 exactly (no extra span gap)."""
    cfg = portland_config
    assert cfg.window_valid
    layouts = compute_siding_layouts(cfg)
    left = next(l for l in layouts if l.wall_name == "Left Wall")
    w_ro = cfg.window_width + 2.0
    hx0 = cfg.window_offset - w_ro / 2.0
    hx1 = cfg.window_offset + w_ro / 2.0
    hz0 = cfg.window_sill_height
    hz1 = hz0 + cfg.window_height + 2.0

    beside = [
        c
        for c in left.cuts
        if c.z0 < hz1 - 0.1
        and c.z0 + c.height_in > hz0 + 0.1
        and (c.span1 <= hx0 + 0.01 or c.span0 >= hx1 - 0.01)
    ]
    assert len(beside) >= 2
    assert any(abs(c.span1 - hx0) < 0.02 for c in beside)
    assert any(abs(c.span0 - hx1) < 0.02 for c in beside)

    panels = build_siding_panels(cfg, layouts)
    for cut in beside:
        prefix = f"Left Wall Siding {cut.label} "
        panel = next(p for p in panels if p["name"].startswith(prefix))
        lo, hi = _panel_span_bounds(panel, "Left Wall")
        assert lo == pytest.approx(cut.span0, abs=0.02)
        assert hi == pytest.approx(cut.span1, abs=0.02)


def _right_wall_panel_z_range(panel: dict, y: float) -> tuple[float, float] | None:
    """Bottom and sloped top Z at y for a Right Wall siding quad (inches)."""
    y_front = panel["p2"][1]
    y_back = panel["p1"][1]
    if y < y_front - 0.01 or y > y_back + 0.01:
        return None
    z_bottom = panel["p2"][2]
    z_top_front = panel["p3"][2]
    z_top_back = panel["p4"][2]
    if y_back - y_front < 0.01:
        z_top = z_top_front
    else:
        t = (y - y_front) / (y_back - y_front)
        z_top = z_top_front + t * (z_top_back - z_top_front)
    return z_bottom, z_top


def test_right_wall_rear_column_covers_sloped_trapezoid(portland_config):
    """Rearmost 48\" column (y 96–144) must fill to the lean-to soffit line."""
    cfg = portland_config
    layouts = compute_siding_layouts(cfg)
    right = next(l for l in layouts if l.wall_name == "Right Wall")
    col3 = [c for c in right.cuts if c.span0 >= 96.0 - 0.01 and c.span1 <= 144.0 + 0.01]
    assert len(col3) == 2
    top_rip = next(c for c in col3 if c.z0 >= SHEET_H - 0.1)
    assert top_rip.z_top0 == pytest.approx(112.0, abs=0.5)
    assert top_rip.z_top1 == pytest.approx(96.0, abs=0.5)

    panels = build_siding_panels(cfg, layouts)
    col3_panels = [
        p
        for p in panels
        if p["name"].startswith("Right Wall") and p.get("type") == "quad"
        and _panel_span_bounds(p, "Right Wall")[0] >= 96.0 - 0.01
    ]
    assert len(col3_panels) == 2

    y0, y1 = 96.0, cfg.L
    for y in (y0 + 3, (y0 + y1) / 2, y1 - 3):
        wall_top = _height_at_y(cfg, y)
        for z in (6.0, 48.0, 90.0, wall_top - 3.0):
            if z > wall_top + 0.01:
                continue
            covered = any(
                (rng := _right_wall_panel_z_range(p, y)) is not None
                and rng[0] - 0.02 <= z <= rng[1] + 0.02
                for p in col3_panels
            )
            assert covered, f"uncovered ({y:.1f}, {z:.1f}) below wall top {wall_top:.1f}"


def test_panel_seam_lines_match_quad_perimeter(portland_config):
    panels = build_siding_panels(portland_config)
    for panel in panels:
        if panel.get("type") != "quad":
            continue
        expected = panel_seam_lines_from_quad(
            panel["p1"], panel["p2"], panel["p3"], panel["p4"]
        )
        assert panel["panel_seam_lines"] == expected


def test_furniture_inside_interior_bounds(portland_config):
    cfg = portland_config
    cfg.show_furniture = True
    elements = calculate_shed_geometry(cfg)
    bounds = get_interior_bounds(cfg.W, cfg.L)
    floor_z = get_floor_z(cfg.foundation_type)
    furniture = [e for e in elements if e["cat"] in FURNITURE_CATEGORIES]
    assert len(furniture) == 7

    for el in furniture:
        ext = _box_extents(el)
        assert ext["x_min"] >= bounds["x_min"] - 0.01, el["name"]
        assert ext["x_max"] <= bounds["x_max"] + 0.01, el["name"]
        assert ext["y_min"] >= bounds["y_min"] - 0.01, el["name"]
        assert ext["y_max"] <= bounds["y_max"] + 0.01, el["name"]
        assert ext["z_min"] >= floor_z - 0.01, el["name"]


def test_furniture_bed_nightstand_gap_portland(portland_config):
    cfg = portland_config
    cfg.show_furniture = True
    elements = calculate_shed_geometry(cfg)
    bounds = get_interior_bounds(cfg.W, cfg.L)
    bed = next(e for e in elements if e["name"] == "Queen Bed Frame")
    nightstand = next(e for e in elements if e["name"] == "Nightstand")
    bed_ext = _box_extents(bed)
    ns_ext = _box_extents(nightstand)

    assert bed_ext["x_max"] == pytest.approx(bounds["x_max"] - 24.0, abs=0.01)
    assert ns_ext["x_min"] >= bed_ext["x_max"] - 0.01
    assert ns_ext["x_max"] <= bounds["x_max"] + 0.01


def test_furniture_mattress_stacks_on_frame(portland_config):
    cfg = portland_config
    cfg.show_furniture = True
    elements = calculate_shed_geometry(cfg)
    floor_z = get_floor_z(cfg.foundation_type)
    frame = next(e for e in elements if e["name"] == "Queen Bed Frame")
    mattress = next(e for e in elements if e["name"] == "Queen Mattress")
    frame_ext = _box_extents(frame)
    mattress_ext = _box_extents(mattress)

    assert frame_ext["z_min"] == pytest.approx(floor_z, abs=0.01)
    assert mattress_ext["z_min"] == pytest.approx(frame_ext["z_max"], abs=0.01)


def test_furniture_on_skid_floor(portland_config):
    cfg = apply_preset("8×8 Minimal Cuts")
    cfg.show_furniture = True
    elements = calculate_shed_geometry(cfg)
    bounds = get_interior_bounds(cfg.W, cfg.L)
    floor_z = get_floor_z(cfg.foundation_type)
    bed = next(e for e in elements if e["name"] == "Queen Bed Frame")
    ext = _box_extents(bed)
    assert ext["z_min"] == pytest.approx(floor_z, abs=0.01)
    assert ext["x_min"] >= bounds["x_min"] - 0.01
    assert ext["x_max"] <= bounds["x_max"] + 0.01


def test_portland_preset_includes_interior_and_electrical():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    assert cfg.interior_finish == "Insulation + Drywall"
    assert cfg.include_electrical is True
    assert cfg.buried_conduit is True


def test_portland_with_electrical_bom_contains_key_items():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    descriptions = " ".join(i["Item Description"] for i in bom)

    assert any("Inspection" in i["Item Description"] for i in bom if i["Category"] == "Electrical Labor & Fees")
    assert any("Subpanel" in i["Item Description"] or "Load Center" in i["Item Description"] for i in bom)
    assert "6/3 UF-B" in descriptions or "Feeder" in descriptions
    assert category_cost_totals(bom, cfg.prices)["Electrical"] > 0


def test_portland_interior_drywall_qty_positive():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    drywall = next(i for i in bom if "Drywall Sheet" in i["Item Description"])
    assert drywall["Qty"] > 0


def test_portland_interior_drywall_lean_to_ceiling_takeoff():
    cfg = apply_preset("Portland 16×12 Lean-To DIY")
    cfg.interior_finish = "Insulation + Drywall"
    cfg.include_electrical = False
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    drywall = next(i for i in bom if "Drywall Sheet" in i["Item Description"])
    # Lean-to sloped ceiling adds area vs flat 16×12 only
    assert drywall["Qty"] >= 22


def test_electrical_category_exclusion(portland_config):
    cfg = portland_config
    cfg.include_electrical = True
    elements = calculate_shed_geometry(cfg)
    bom, _meta = build_bom(cfg, elements)
    full = sum_bom_total(bom, cfg.prices)
    prices = PriceConfig(**{**cfg.prices.__dict__, "include_electrical": False})
    reduced = sum_bom_total(bom, prices)
    electrical_only = category_cost_totals(bom, cfg.prices)["Electrical"]
    assert reduced == pytest.approx(full - electrical_only)
    assert electrical_only > 0
