
"""Bill of materials assembly, takeoffs, and cost categories."""

from __future__ import annotations

import math
from typing import Any

from config import PriceConfig, ShedConfig
from cuts import run_bin_packing, get_raw_cut_list
from foundation_spec import synthetic_fiber_bom_description
from siding_layout import count_wall_siding_sheets

# Map detailed BOM categories to summary cost buckets
CATEGORY_MAP = {
    "Foundation & Base": "Foundation",
    "Foundation Labor": "Foundation",
    "Framing Lumber": "Framing",
    "Sheathing & Siding": "Envelope",
    "Roofing": "Envelope",
    "Extreme Weatherproofing": "Envelope",
    "Doors & Windows": "Openings",
    "Hardware & Nails": "Framing",
    "Finishing & Trim": "Finishes",
    "Insulation & Interior Finish": "Finishes",
    "Electrical Materials": "Electrical",
    "Electrical Labor & Fees": "Electrical",
    "Logistics & Tooling": "Logistics",
}

SUMMARY_BUCKETS = (
    "Foundation", "Framing", "Envelope", "Openings", "Finishes", "Electrical", "Logistics",
)

_CATEGORY_INCLUDE_ATTR = {
    "Foundation": "include_foundation",
    "Framing": "include_framing",
    "Envelope": "include_envelope",
    "Openings": "include_openings",
    "Finishes": "include_finishes",
    "Electrical": "include_electrical",
    "Logistics": "include_logistics",
}


def bom_item_key(item: dict) -> str:
    """Stable key for line-item include/exclude in session state."""
    return item.get("Item ID") or f"{item['Category']}|{item['Item Description']}"


def _bom_row(item_id: str, category: str, description: str, qty: float, unit_cost: float) -> dict:
    return {
        "Item ID": item_id,
        "Category": category,
        "Item Description": description,
        "Qty": qty,
        "Unit Cost": unit_cost,
        "Total Cost": qty * unit_cost,
    }


def is_slab_adjacent_item(item: dict) -> bool:
    """Slab-adjacent costs shown in Foundation (full) metric only."""
    desc = item["Item Description"]
    cat = item["Category"]
    if "J-Bolt" in desc or "Anchor J-Bolt" in desc:
        return True
    if "Sill Sealer" in desc or "Sill Pan" in desc:
        return True
    if cat == "Framing Lumber" and "2x4" in desc and "(Treated PT)" in desc:
        return True
    return False


def _category_bucket(item: dict) -> str:
    return CATEGORY_MAP.get(item["Category"], "Logistics")


def _category_included(bucket: str, prices: PriceConfig | None) -> bool:
    if prices is None:
        return True
    attr = _CATEGORY_INCLUDE_ATTR.get(bucket)
    return bool(getattr(prices, attr, True)) if attr else True


def is_bom_item_included(
    item: dict,
    prices: PriceConfig | None = None,
    line_includes: dict[str, bool] | None = None,
) -> bool:
    """Whether a BOM row counts toward totals and category metrics."""
    key = bom_item_key(item)
    if line_includes is not None and line_includes.get(key) is False:
        return False
    if (
        prices is not None
        and item["Category"] == "Foundation Labor"
        and not prices.include_diy_labor
    ):
        return False
    bucket = _category_bucket(item)
    return _category_included(bucket, prices)


def sum_bom_total(
    bom: list[dict],
    prices: PriceConfig | None = None,
    line_includes: dict[str, bool] | None = None,
) -> float:
    """Sum Total Cost for included BOM rows."""
    return sum(
        float(item["Total Cost"])
        for item in bom
        if is_bom_item_included(item, prices, line_includes)
    )


def count_excluded_bom_items(
    bom: list[dict],
    prices: PriceConfig | None = None,
    line_includes: dict[str, bool] | None = None,
) -> int:
    return sum(1 for item in bom if not is_bom_item_included(item, prices, line_includes))


def category_cost_totals(
    bom: list[dict],
    prices: PriceConfig | None = None,
    line_includes: dict[str, bool] | None = None,
) -> dict[str, float]:
    totals: dict[str, float] = {bucket: 0.0 for bucket in SUMMARY_BUCKETS}
    for item in bom:
        if not is_bom_item_included(item, prices, line_includes):
            continue
        bucket = _category_bucket(item)
        totals[bucket] = totals.get(bucket, 0.0) + float(item["Total Cost"])
    return totals


def foundation_full_total(
    bom: list[dict],
    prices: PriceConfig | None = None,
    line_includes: dict[str, bool] | None = None,
) -> float:
    """Foundation bucket plus slab-adjacent framing/envelope rows."""
    base = category_cost_totals(bom, prices, line_includes).get("Foundation", 0.0)
    adjacent = sum(
        float(item["Total Cost"])
        for item in bom
        if is_slab_adjacent_item(item) and is_bom_item_included(item, prices, line_includes)
    )
    return base + adjacent


def build_stock_options(prices: PriceConfig) -> dict:
    return {
        "2x4": [
            {"len_ft": 8, "len_in": 96.0, "price": prices.price_2x4_8},
            {"len_ft": 12, "len_in": 144.0, "price": prices.price_2x4_12},
            {"len_ft": 16, "len_in": 192.0, "price": prices.price_2x4_16},
        ],
        "2x4 PT": [
            {"len_ft": 8, "len_in": 96.0, "price": prices.price_2x4_8_pt},
            {"len_ft": 12, "len_in": 144.0, "price": prices.price_2x4_12_pt},
            {"len_ft": 16, "len_in": 192.0, "price": prices.price_2x4_16_pt},
        ],
        "2x6": [
            {"len_ft": 8, "len_in": 96.0, "price": prices.price_2x6_8},
            {"len_ft": 12, "len_in": 144.0, "price": prices.price_2x6_12},
            {"len_ft": 16, "len_in": 192.0, "price": prices.price_2x6_16},
        ],
        "4x4": [
            {"len_ft": 12, "len_in": 144.0, "price": prices.price_4x4_12},
        ],
    }


def _lumber_bom_description(size: str, len_ft: int) -> str:
    """Human-readable framing lumber line for a packed stock size."""
    if size == "2x4 PT":
        dim = "2x4"
        suffix = " (Treated PT)"
    elif size.startswith("2x"):
        dim = size
        suffix = " (Standard)"
    elif size.startswith("4x"):
        dim = size
        suffix = " (Standard)"
    else:
        dim = size
        suffix = ""
    return f"{dim} - {len_ft}' Board{suffix}"


def _interior_surface_areas(
    config: ShedConfig,
    door_qty: int,
    window_qty: int,
) -> tuple[float, float]:
    """Return (wall_area_sqft, ceiling_area_sqft) for insulation and finish takeoffs."""
    W, L, H = config.W, config.L, config.H
    Rise = config.Rise
    theta = config.theta
    door_area = (config.door_width * config.door_height) / 144.0 if door_qty > 0 else 0.0
    window_area = (
        (config.window_width * config.window_height) / 144.0 if window_qty > 0 else 0.0
    )

    if config.roof_style == "Lean-To":
        front_wall = W * (H + Rise) / 144.0
        back_wall = W * H / 144.0
        side_wall = L * (H + (H + Rise)) / 2.0 / 144.0
        wall_area_sqft = max(
            0.0,
            front_wall + back_wall + 2.0 * side_wall - door_area - window_area,
        )
        ceiling_area_sqft = (W * L / math.cos(theta)) / 144.0
    else:
        wall_area_sqft = max(
            0.0,
            ((2.0 * (W + L) * H) / 144.0) - door_area - window_area,
        )
        ceiling_area_sqft = (W * L / math.cos(theta)) / 144.0

    return wall_area_sqft, ceiling_area_sqft


def _feeder_wire_length_ft(feeder_distance_ft: int) -> float:
    """One-way trench distance × 2 (slack) + 10% waste."""
    return math.ceil(feeder_distance_ft * 2.0 * 1.10)


def build_electrical_bom(config: ShedConfig) -> list[dict]:
    """Electrical package BOM rows when include_electrical is enabled."""
    if not config.include_electrical:
        return []

    prices = config.prices
    amps = config.electrical_service_amps
    feeder_ft = _feeder_wire_length_ft(config.feeder_distance_ft)
    interior_ft = max(config.width_ft, config.length_ft) * 4.0 + 40.0
    rough_in_ft = math.ceil(interior_ft * 1.15)

    subpanel_price = (
        prices.price_subpanel_100a if amps >= 100 else prices.price_subpanel_60a
    )
    subpanel_label = f"{amps}A Load Center / Subpanel (6–12 space)"

    rows: list[dict] = [
        _bom_row(
            "elec-subpanel",
            "Electrical Materials",
            subpanel_label,
            1,
            subpanel_price,
        ),
        _bom_row(
            "elec-main-breaker",
            "Electrical Materials",
            f"2-Pole {amps}A Breaker (main panel feed)",
            1,
            prices.price_breakers_assorted,
        ),
    ]

    if config.buried_conduit:
        feeder_desc = f'6/3 UF-B Feeder Cable ({feeder_ft} lf, house to shed)'
        rows.append(_bom_row(
            "elec-feeder",
            "Electrical Materials",
            feeder_desc,
            feeder_ft,
            prices.price_feeder_6_3_per_ft,
        ))
        conduit_ft = feeder_ft
        rows.append(_bom_row(
            "elec-conduit",
            "Electrical Materials",
            f'1" PVC Conduit + fittings ({conduit_ft} lf, buried)',
            conduit_ft,
            prices.price_conduit_1inch_per_ft,
        ))
    else:
        rows.append(_bom_row(
            "elec-feeder",
            "Electrical Materials",
            f'6/3 UF-B Direct-Bury Feeder ({feeder_ft} lf)',
            feeder_ft,
            prices.price_feeder_6_3_per_ft,
        ))

    rows.extend([
        _bom_row(
            "elec-rough-in",
            "Electrical Materials",
            f"12/2 NM-B Branch Circuits ({rough_in_ft} lf rough-in)",
            rough_in_ft,
            prices.price_wire_12_2_per_ft,
        ),
        _bom_row(
            "elec-devices",
            "Electrical Materials",
            "Outlets, Switches, LED Fixtures & GFCI Kit (shed office/bedroom)",
            1,
            prices.price_outlets_switches_lights,
        ),
        _bom_row(
            "elec-ground",
            "Electrical Materials",
            "Ground Rod, Clamp & #6 Ground Wire (detached structure)",
            1,
            prices.price_ground_rod_kit,
        ),
        _bom_row(
            "elec-permit",
            "Electrical Labor & Fees",
            "Electrical Permit (City of Portland planning estimate)",
            1,
            prices.price_electrical_permit,
        ),
        _bom_row(
            "elec-inspection",
            "Electrical Labor & Fees",
            "Electrical Inspection (rough-in + final)",
            1,
            prices.price_electrical_inspection,
        ),
    ])

    if prices.include_electrician_labor and prices.price_licensed_electrician_labor > 0:
        rows.append(_bom_row(
            "elec-labor",
            "Electrical Labor & Fees",
            "Licensed Electrician Labor (trench, pull, panel & devices)",
            1,
            prices.price_licensed_electrician_labor,
        ))

    return rows

    """Count studs and plates for test assertions."""
    counts = {"studs": 0, "plates": 0, "headers": 0}
    for el in elements:
        name = el.get("name", "")
        if "Stud" in name and "Cripple" not in name and "Backer" not in name:
            counts["studs"] += 1
        elif "Plate" in name:
            counts["plates"] += 1
        elif "Header" in name:
            counts["headers"] += 1
    return counts


def build_bom(config: ShedConfig, elements: list[dict]) -> tuple[list[dict], dict[str, Any]]:
    """Build full BOM and return metadata dict for UI metrics."""
    W, L, H = config.W, config.L, config.H
    width_ft, length_ft, height_ft = config.width_ft, config.length_ft, config.height_ft
    pitch, theta = config.pitch, config.theta
    Rise = config.Rise
    prices = config.prices
    roof_style = config.roof_style
    foundation_type = config.foundation_type
    overhang_in = config.overhang_in
    front_overhang_in = config.front_overhang_in
    slab_sizing = config.slab_sizing
    slab_thickness = config.slab_thickness
    apron_depth_ft = config.apron_depth_ft
    apron_depth_in = config.apron_depth_in
    interior_finish = config.interior_finish
    door_valid = config.door_valid
    window_valid = config.window_valid
    door_width, door_height = config.door_width, config.door_height
    window_width, window_height = config.window_width, config.window_height
    window_sill_height = config.window_sill_height
    enclosed_eaves = config.enclosed_eaves

    raw_cut_list = get_raw_cut_list(elements, roof_style)
    packing_results = run_bin_packing(raw_cut_list, build_stock_options(prices), None)
    total_bolts = sum(1 for el in elements if "J-Bolt" in el.get("name", ""))
    lumber_counts = {size: len(bins) for size, bins in packing_results.items()}


    # Calculate Sheathing Sheets (4x8 Plywood/OSB)
    if foundation_type == "Concrete Slab":
        floor_sheets = 0
    else:
        floor_area_sq_ft = (W * L) / 144.0
        floor_sheets = math.ceil(floor_area_sq_ft / 32.0)

    if roof_style == "Lean-To":
        total_wall_sheathing_sq_ft = (W + L) * (2.0 * H + Rise) / 144.0
        wall_sheets = count_wall_siding_sheets(config)

        raft_slope_len_in = (L + 2.0 * overhang_in) / math.cos(theta)
        total_roof_area_sq_ft = (raft_slope_len_in / 12.0) * ((W + 24.0) / 12.0)
        roof_sheets = math.ceil(total_roof_area_sq_ft / 32.0)
    else:
        wall_perimeter_ft = (W * 2 + L * 2) / 12.0
        wall_sheathing_sq_ft = wall_perimeter_ft * height_ft
        ridge_h_ft = (W/2 * (pitch/12)) / 12.0
        gable_area_sq_ft = width_ft * ridge_h_ft
        total_wall_sheathing_sq_ft = wall_sheathing_sq_ft + gable_area_sq_ft
        wall_sheets = count_wall_siding_sheets(config)

        raft_run = W / 2.0
        raft_slope_len_in = (raft_run) / math.cos(theta) + overhang_in
        total_roof_area_sq_ft = 2 * (raft_slope_len_in / 12.0) * (L / 12.0)
        roof_sheets = math.ceil(total_roof_area_sq_ft / 32.0)

    total_plywood_sheets = floor_sheets + wall_sheets + roof_sheets

    # Compute costs for sheet materials individually
    floor_plywood_cost = floor_sheets * prices.price_osb_3_4
    wall_siding_cost = wall_sheets * prices.price_t1_11
    roof_sheathing_cost = roof_sheets * prices.price_plywood

    # Doors & Windows Quantities & Costs
    door_qty = 1 if door_valid else 0
    door_cost = door_qty * prices.price_door

    window_qty = 1 if window_valid else 0
    window_cost = window_qty * prices.price_window

    # Roofing Material Calculations
    shingle_bundles = math.ceil(total_roof_area_sq_ft / 33.3)
    shingles_cost = shingle_bundles * prices.price_shingles

    felt_rolls = math.ceil(total_roof_area_sq_ft / 400.0)
    felt_cost = felt_rolls * prices.price_felt

    if roof_style == "Gable":
        ridge_cap_bundles = math.ceil((L / 12.0) / 35.0)
    else:
        ridge_cap_bundles = 0
    ridge_cap_cost = ridge_cap_bundles * prices.price_ridge_cap

    if roof_style == "Lean-To":
        drip_edge_len_in = 2 * raft_slope_len_in + 2 * (W + 24.0)
    else:
        drip_edge_len_in = 4 * raft_slope_len_in + 2 * L
    drip_edge_pieces = math.ceil(drip_edge_len_in / 120.0)
    drip_edge_cost = drip_edge_pieces * prices.price_drip_edge

    # Fasteners & Nails Calculations
    framing_nails_boxes = math.ceil(len(raw_cut_list) / 75.0)
    framing_nails_cost = framing_nails_boxes * prices.price_framing_nails

    total_sheets = floor_sheets + wall_sheets + roof_sheets
    siding_nails_boxes = math.ceil(total_sheets / 6.0)
    siding_nails_cost = siding_nails_boxes * prices.price_siding_nails

    roofing_nails_boxes = math.ceil(shingle_bundles / 4.0)
    roofing_nails_cost = roofing_nails_boxes * prices.price_roofing_nails

    # Finishing Layers Calculations
    # Corner Trim (1x4x10' boards)
    if roof_style == "Lean-To":
        corner_trim_len_in = 2 * H + 2 * (H + Rise)
    else:
        corner_trim_len_in = 4 * H
    corner_trim_pieces = math.ceil(corner_trim_len_in / 120.0)
    corner_trim_cost = corner_trim_pieces * prices.price_1x4_10

    # Fascia/Eave Trim (1x6x12' boards)
    if roof_style == "Lean-To":
        fascia_trim_len_in = 2 * (W + 2 * overhang_in) + 2 * raft_slope_len_in
    else:
        fascia_trim_len_in = 2 * L + 4 * raft_slope_len_in
    fascia_trim_pieces = math.ceil(fascia_trim_len_in / 144.0)
    fascia_trim_cost = fascia_trim_pieces * prices.price_1x6_12

    # Exterior Paint/Stain (Gallons)
    paint_gallons = math.ceil((total_wall_sheathing_sq_ft * 2.0) / 350.0)
    paint_cost = paint_gallons * prices.price_paint

    # House Wrap (Rolls)
    housewrap_rolls = math.ceil(total_wall_sheathing_sq_ft / 150.0)
    housewrap_cost = housewrap_rolls * prices.price_housewrap

    # Ridge Vent (4' pieces, Gable only)
    if roof_style == "Gable":
        ridge_vent_pieces = math.ceil((L / 12.0) / 4.0)
    else:
        ridge_vent_pieces = 0
    ridge_vent_cost = ridge_vent_pieces * prices.price_ridge_vent

    # Starter Shingles (Bundles)
    if roof_style == "Lean-To":
        eave_len_in = 2 * (W + 2 * overhang_in)
    else:
        eave_len_in = 2 * L
    starter_shingles_bundles = math.ceil(eave_len_in / 1200.0)
    starter_shingles_cost = starter_shingles_bundles * prices.price_starter_shingles

    finishing_cost = corner_trim_cost + fascia_trim_cost + paint_cost + housewrap_cost + ridge_vent_cost + starter_shingles_cost



    # -----------------------------------------------------------------------------
    # 3D PLOTLY RENDERER
    # -----------------------------------------------------------------------------
    class MeshBuilder:
        def __init__(self):
            self.x = []
            self.y = []
            self.z = []
            self.i = []
            self.j = []
            self.k = []
            self.vertex_count = 0

        def add_box(self, x_center, y_center, z_center, dx, dy, dz, rx=0.0, ry=0.0, rz=0.0):
            vertices = np.array([
                [-0.5, -0.5, -0.5],
                [ 0.5, -0.5, -0.5],
                [ 0.5,  0.5, -0.5],
                [-0.5,  0.5, -0.5],
                [-0.5, -0.5,  0.5],
                [ 0.5, -0.5,  0.5],
                [ 0.5,  0.5,  0.5],
                [-0.5,  0.5,  0.5]
            ])
            vertices[:, 0] *= dx
            vertices[:, 1] *= dy
            vertices[:, 2] *= dz

            if rx != 0.0 or ry != 0.0 or rz != 0.0:
                cx, sx = math.cos(rx), math.sin(rx)
                Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])

                cy, sy = math.cos(ry), math.sin(ry)
                Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])

                cz, sz = math.cos(rz), math.sin(rz)
                Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])

                R = Rz @ Ry @ Rx
                vertices = vertices @ R.T

            vertices[:, 0] += x_center
            vertices[:, 1] += y_center
            vertices[:, 2] += z_center

            self.x.extend(vertices[:, 0].tolist())
            self.y.extend(vertices[:, 1].tolist())
            self.z.extend(vertices[:, 2].tolist())

            box_faces = np.array([
                [0, 1, 2], [0, 2, 3], # Bottom
                [4, 5, 6], [4, 6, 7], # Top
                [0, 1, 5], [0, 5, 4], # Front
                [2, 3, 7], [2, 7, 6], # Back
                [0, 3, 7], [0, 7, 4], # Left
                [1, 2, 6], [1, 6, 5]  # Right
            ])
            box_faces += self.vertex_count

            self.i.extend(box_faces[:, 0].tolist())
            self.j.extend(box_faces[:, 1].tolist())
            self.k.extend(box_faces[:, 2].tolist())

            self.vertex_count += 8

        def add_triangle(self, p1, p2, p3):
            self.x.extend([p1[0], p2[0], p3[0]])
            self.y.extend([p1[1], p2[1], p3[1]])
            self.z.extend([p1[2], p2[2], p3[2]])

            self.i.append(self.vertex_count)
            self.j.append(self.vertex_count + 1)
            self.k.append(self.vertex_count + 2)

            self.vertex_count += 3

    class WireframeBuilder:
        def __init__(self):
            self.x = []
            self.y = []
            self.z = []

        def add_box_edges(self, x_center, y_center, z_center, dx, dy, dz, rx=0.0, ry=0.0, rz=0.0):
            vertices = np.array([
                [-0.5, -0.5, -0.5],
                [ 0.5, -0.5, -0.5],
                [ 0.5,  0.5, -0.5],
                [-0.5,  0.5, -0.5],
                [-0.5, -0.5,  0.5],
                [ 0.5, -0.5,  0.5],
                [ 0.5,  0.5,  0.5],
                [-0.5,  0.5,  0.5]
            ])
            vertices[:, 0] *= dx
            vertices[:, 1] *= dy
            vertices[:, 2] *= dz

            if rx != 0.0 or ry != 0.0 or rz != 0.0:
                cx, sx = math.cos(rx), math.sin(rx)
                Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
                cy, sy = math.cos(ry), math.sin(ry)
                Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
                cz, sz = math.cos(rz), math.sin(rz)
                Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
                R = Rz @ Ry @ Rx
                vertices = vertices @ R.T

            vertices[:, 0] += x_center
            vertices[:, 1] += y_center
            vertices[:, 2] += z_center

            idx = [
                0, 1, 2, 3, 0, 4, 5, 6, 7, 4, None,
                1, 5, None,
                2, 6, None,
                3, 7
            ]
            for k in idx:
                if k is None:
                    self.x.append(None)
                    self.y.append(None)
                    self.z.append(None)
                else:
                    self.x.append(vertices[k, 0])
                    self.y.append(vertices[k, 1])
                    self.z.append(vertices[k, 2])
            self.x.append(None)
            self.y.append(None)
            self.z.append(None)

        def add_triangle_edges(self, p1, p2, p3):
            self.x.extend([p1[0], p2[0], p3[0], p1[0], None])
            self.y.extend([p1[1], p2[1], p3[1], p1[1], None])
            self.z.extend([p1[2], p2[2], p3[2], p1[2], None])

        def add_quad_edges(self, p1, p2, p3, p4):
            self.x.extend([p1[0], p2[0], p3[0], p4[0], p1[0], None])
            self.y.extend([p1[1], p2[1], p3[1], p4[1], p1[1], None])
            self.z.extend([p1[2], p2[2], p3[2], p4[2], p1[2], None])

    def draw_shed_3d(elements, visual_mode, siding_hex, shingle_hex, trim_hex):
        fig = go.Figure()
        scale = 1.0 / 12.0

        # Filter elements to render based on View Mode
        if visual_mode == "Framing Mode":
            filtered_elements = [el for el in elements if el["cat"] not in ["Siding", "Roof Shingles", "Door Panel", "Window Panel", "Fascia Trim"]]
        else:
            finished_cats = ["Siding", "Roof Shingles", "Door Panel", "Window Panel", "Floor Plate", "Bed Frame", "Bed Mattress", "Pillows", "Nightstand", "Decor", "Fascia Trim", "Roof"]
            filtered_elements = []
            for el in elements:
                if el["cat"] in finished_cats or el["cat"] == "Floor" and el["name"] in ["Concrete Pad", "Skid (Left)", "Skid (Center)", "Skid (Right)", "Rim Joist (Left)", "Rim Joist (Right)"]:
                    filtered_elements.append(el)

        categories = {}
        for el in filtered_elements:
            key = (el["cat"], el.get("size", ""))
            if key not in categories:
                categories[key] = []
            categories[key].append(el)

        for (cat_name, sub_size), el_list in categories.items():
            mesh = MeshBuilder()
            wire = WireframeBuilder()

            color = el_list[0]["color"]
            opacity = 0.85
            if cat_name == "Floor Plate":
                opacity = 0.35 if sub_size == "Plywood" else 0.5
            elif cat_name == "Window Panel" and sub_size == "Glass":
                opacity = 0.4
            elif cat_name in ["Roof Shingles", "Siding", "Fascia Trim", "Roof"]:
                opacity = 1.0

            # Custom Styling Override for Finished Mode
            if visual_mode == "Finished Mode":
                if cat_name == "Siding":
                    color = siding_hex
                elif cat_name == "Roof Shingles":
                    color = shingle_hex
                elif cat_name == "Window Panel":
                    if sub_size == "Glass":
                        color = "#A1B9C9" # Premium reflective blue-grey glass
                    elif sub_size == "Window Frame":
                        color = trim_hex
                elif cat_name == "Door Panel":
                    if sub_size == "Door":
                        color = "#5C4033" # Premium stained walnut door
                    elif sub_size == "Door Trim":
                        color = trim_hex  # Casing trim matches the window trim
                    elif sub_size == "Hardware":
                        color = "#1A1A1A"  # Dark metal hardware
                elif cat_name == "Fascia Trim":
                    color = trim_hex
                elif cat_name == "Roof":
                    color = trim_hex

            for el in el_list:
                if el.get("type") == "triangle":
                    p1_scaled = [c * scale for c in el["p1"]]
                    p2_scaled = [c * scale for c in el["p2"]]
                    p3_scaled = [c * scale for c in el["p3"]]
                    mesh.add_triangle(p1_scaled, p2_scaled, p3_scaled)
                    wire.add_triangle_edges(p1_scaled, p2_scaled, p3_scaled)
                elif el.get("type") == "quad":
                    p1_scaled = [c * scale for c in el["p1"]]
                    p2_scaled = [c * scale for c in el["p2"]]
                    p3_scaled = [c * scale for c in el["p3"]]
                    p4_scaled = [c * scale for c in el["p4"]]
                    mesh.add_triangle(p1_scaled, p2_scaled, p3_scaled)
                    mesh.add_triangle(p1_scaled, p3_scaled, p4_scaled)
                    wire.add_quad_edges(p1_scaled, p2_scaled, p3_scaled, p4_scaled)
                else:
                    rx = el.get("rx", 0.0)
                    ry = el.get("ry", 0.0)
                    rz = el.get("rz", 0.0)
                    mesh.add_box(el["x"]*scale, el["y"]*scale, el["z"]*scale, el["dx"]*scale, el["dy"]*scale, el["dz"]*scale, rx, ry, rz)
                    wire.add_box_edges(el["x"]*scale, el["y"]*scale, el["z"]*scale, el["dx"]*scale, el["dy"]*scale, el["dz"]*scale, rx, ry, rz)

            legend_name = cat_name
            if cat_name == "Window Panel":
                legend_name = f"Window {sub_size}"
            elif cat_name == "Floor Plate" and sub_size == "Concrete":
                legend_name = "Concrete Slab Base"

            fig.add_trace(go.Mesh3d(
                x=mesh.x, y=mesh.y, z=mesh.z,
                i=mesh.i, j=mesh.j, k=mesh.k,
                color=color, opacity=opacity,
                name=legend_name, showlegend=True,
                hoverinfo="name",
                flatshading=True,
                lighting=dict(
                    ambient=0.7,
                    diffuse=0.8,
                    specular=0.15,
                    roughness=0.9,
                    fresnel=0.2
                ),
                lightposition=dict(x=100, y=150, z=200)
            ))

            fig.add_trace(go.Scatter3d(
                x=wire.x, y=wire.y, z=wire.z,
                mode='lines',
                line=dict(color='black', width=1.5),
                showlegend=False,
                hoverinfo='none'
            ))

        fig.update_layout(
            scene=dict(
                xaxis=dict(title='Width (X, ft)', backgroundcolor="rgba(0,0,0,0)", gridcolor="rgba(255,255,255,0.1)", showbackground=False),
                yaxis=dict(title='Length (Y, ft)', backgroundcolor="rgba(0,0,0,0)", gridcolor="rgba(255,255,255,0.1)", showbackground=False),
                zaxis=dict(title='Height (Z, ft)', backgroundcolor="rgba(0,0,0,0)", gridcolor="rgba(255,255,255,0.1)", showbackground=False),
                aspectmode='data'
            ),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=0, r=0, b=0, t=30),
            height=700,
            legend=dict(
                yanchor="top",
                y=0.99,
                xanchor="left",
                x=0.01,
                bgcolor="rgba(0,0,0,0.5)",
                font=dict(color="white")
            )
        )
        return fig

    # -----------------------------------------------------------------------------
    # OPENSCAD MODEL COMPILER
    # -----------------------------------------------------------------------------
    def generate_openscad_code(elements):
        scad_code = []
        scad_code.append("// 🏡 Parametric Shed Model generated by Python Shed Builder")
        scad_code.append(f"// Dimensions: Width={W}in, Length={L}in, Wall Height={H}in")
        scad_code.append(f"// Roof Style={roof_style}, Foundation={foundation_type}")
        scad_code.append(f"// Roof Pitch={pitch}/12\n")
        scad_code.append("$fn = 50;\n")

        color_map = {
            "saddlebrown": "SaddleBrown",
            "peru": "Peru",
            "chocolate": "Chocolate",
            "darkkhaki": "DarkKhaki",
            "goldenrod": "Goldenrod",
            "gold": "Gold",
            "darkorange": "DarkOrange",
            "orange": "Orange",
            "orangered": "OrangeRed",
            "lightsalmon": "LightSalmon",
            "crimson": "Crimson",
            "indianred": "IndianRed",
            "khaki": "Khaki",
            "olive": "Olive",
            "lightgrey": "LightGray",
            "silver": "Silver",
            "sienna": "Sienna",
            "skyblue": "SkyBlue",
            "darkslategrey": "DarkSlateGray"
        }

        for el in elements:
            # Exclude siding/shingles/furniture from SCAD to keep it strictly focused on framing plans
            if el["cat"] in ["Siding", "Roof Shingles", "Door Panel", "Window Panel", "Bed Frame", "Bed Mattress", "Pillows", "Nightstand", "Decor", "Fascia Trim"] or el.get("type") in ["triangle", "quad"]:
                continue

            x, y, z = el["x"], el["y"], el["z"]
            dx, dy, dz = el["dx"], el["dy"], el["dz"]
            rx = math.degrees(el.get("rx", 0.0))
            ry = math.degrees(el.get("ry", 0.0))
            rz = math.degrees(el.get("rz", 0.0))

            color_name = color_map.get(el["color"], "BurlyWood")

            scad_code.append(f"color(\"{color_name}\")")
            scad_code.append(f"  translate([{x:.2f}, {y:.2f}, {z:.2f}])")
            scad_code.append(f"    rotate([{rx:.2f}, {ry:.2f}, {rz:.2f}])")
            scad_code.append(f"      cube([{dx:.2f}, {dy:.2f}, {dz:.2f}], center=true);")
            scad_code.append("")

        return "\n".join(scad_code)

    openscad_output = generate_openscad_code(elements)

    # -----------------------------------------------------------------------------
    # DASHBOARD LAYOUT & METRICS DISPLAY
    # -----------------------------------------------------------------------------
    # Calculate Anchor Bolts count
    total_bolts = sum(1 for el in elements if "J-Bolt" in el["name"])

    # Calculate lumber counts and total framing members
    lumber_counts = {}
    for size, bins in packing_results.items():
        lumber_counts[size] = len(bins)

    # Build the Bill of Materials (BOM)
    lumber_bom = []

    # 1. Framing Lumber
    for size, bins in packing_results.items():
        stock_summary = {}
        for b in bins:
            len_ft = b["stock_len_ft"]
            if len_ft not in stock_summary:
                stock_summary[len_ft] = {"qty": 0, "price": b["price"]}
            stock_summary[len_ft]["qty"] += 1

        for len_ft, data in sorted(stock_summary.items()):
            lumber_bom.append({
                "Category": "Framing Lumber",
                "Item Description": _lumber_bom_description(size, len_ft),
                "Qty": data["qty"],
                "Unit Cost": data["price"],
                "Total Cost": data["qty"] * data["price"]
            })

    # 2. Sheathing & Siding
    if floor_sheets > 0:
        lumber_bom.append({
            "Category": "Sheathing & Siding",
            "Item Description": "4x8' OSB Sheet (3/4\") - Subfloor",
            "Qty": floor_sheets,
            "Unit Cost": prices.price_osb_3_4,
            "Total Cost": floor_plywood_cost
        })
    if wall_sheets > 0:
        lumber_bom.append({
            "Category": "Sheathing & Siding",
            "Item Description": "4x8' T1-11 Siding Panel - Exterior Walls",
            "Qty": wall_sheets,
            "Unit Cost": prices.price_t1_11,
            "Total Cost": wall_siding_cost
        })
    if roof_sheets > 0:
        lumber_bom.append({
            "Category": "Sheathing & Siding",
            "Item Description": "4x8' OSB Sheet (1/2\") - Roof Deck",
            "Qty": roof_sheets,
            "Unit Cost": prices.price_plywood,
            "Total Cost": roof_sheathing_cost
        })

    # 3. Roofing Materials
    if shingle_bundles > 0:
        lumber_bom.append({
            "Category": "Roofing",
            "Item Description": "3-Tab Asphalt Shingles (Bundle)",
            "Qty": shingle_bundles,
            "Unit Cost": prices.price_shingles,
            "Total Cost": shingles_cost
        })
    if felt_rolls > 0:
        lumber_bom.append({
            "Category": "Roofing",
            "Item Description": "15 lb Roofing Felt Underlayment (Roll)",
            "Qty": felt_rolls,
            "Unit Cost": prices.price_felt,
            "Total Cost": felt_cost
        })
    if ridge_cap_bundles > 0:
        lumber_bom.append({
            "Category": "Roofing",
            "Item Description": "Ridge Cap Shingles (Bundle)",
            "Qty": ridge_cap_bundles,
            "Unit Cost": prices.price_ridge_cap,
            "Total Cost": ridge_cap_cost
        })
    if drip_edge_pieces > 0:
        lumber_bom.append({
            "Category": "Roofing",
            "Item Description": "Aluminum Drip Edge (10' Piece)",
            "Qty": drip_edge_pieces,
            "Unit Cost": prices.price_drip_edge,
            "Total Cost": drip_edge_cost
        })

    # 4. Openings (Doors & Windows)
    if door_qty > 0:
        lumber_bom.append({
            "Category": "Doors & Windows",
            "Item Description": f"Pre-Hung Exterior Door ({door_width}\"x{door_height}\")",
            "Qty": door_qty,
            "Unit Cost": prices.price_door,
            "Total Cost": door_cost
        })
    if window_qty > 0:
        lumber_bom.append({
            "Category": "Doors & Windows",
            "Item Description": f"Shed Window Unit ({window_width}\"x{window_height}\")",
            "Qty": window_qty,
            "Unit Cost": prices.price_window,
            "Total Cost": window_cost
        })

    # 5. Hardware & Fasteners
    if total_bolts > 0:
        lumber_bom.append({
            "Category": "Hardware & Nails",
            "Item Description": "1/2\" x 10\" Anchor J-Bolt (Galvanized)",
            "Qty": total_bolts,
            "Unit Cost": prices.price_jbolt,
            "Total Cost": total_bolts * prices.price_jbolt
        })
    if framing_nails_boxes > 0:
        lumber_bom.append({
            "Category": "Hardware & Nails",
            "Item Description": "16d Framing Nails (5 lb Box)",
            "Qty": framing_nails_boxes,
            "Unit Cost": prices.price_framing_nails,
            "Total Cost": framing_nails_cost
        })
    if siding_nails_boxes > 0:
        lumber_bom.append({
            "Category": "Hardware & Nails",
            "Item Description": "8d Siding Nails (5 lb Box)",
            "Qty": siding_nails_boxes,
            "Unit Cost": prices.price_siding_nails,
            "Total Cost": siding_nails_cost
        })
    if roofing_nails_boxes > 0:
        lumber_bom.append({
            "Category": "Hardware & Nails",
            "Item Description": "1-1/4\" Galvanized Roofing Nails (5 lb Box)",
            "Qty": roofing_nails_boxes,
            "Unit Cost": prices.price_roofing_nails,
            "Total Cost": roofing_nails_cost
        })

    # 6. Finishing Layers (Paint & Trim)
    if corner_trim_pieces > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "1x4 - 10' Corner Trim Board (Standard)",
            "Qty": corner_trim_pieces,
            "Unit Cost": prices.price_1x4_10,
            "Total Cost": corner_trim_cost
        })
    if fascia_trim_pieces > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "1x6 - 12' Fascia Trim Board (Standard)",
            "Qty": fascia_trim_pieces,
            "Unit Cost": prices.price_1x6_12,
            "Total Cost": fascia_trim_cost
        })
    if paint_gallons > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "Exterior Paint/Stain (Gallon)",
            "Qty": paint_gallons,
            "Unit Cost": prices.price_paint,
            "Total Cost": paint_cost
        })
    if housewrap_rolls > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "House Wrap Moisture Barrier (150 sq ft Roll)",
            "Qty": housewrap_rolls,
            "Unit Cost": prices.price_housewrap,
            "Total Cost": housewrap_cost
        })
    if ridge_vent_pieces > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "Ridge Vent (4' Piece)",
            "Qty": ridge_vent_pieces,
            "Unit Cost": prices.price_ridge_vent,
            "Total Cost": ridge_vent_cost
        })
    if starter_shingles_bundles > 0:
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "Starter Shingle (Bundle)",
            "Qty": starter_shingles_bundles,
            "Unit Cost": prices.price_starter_shingles,
            "Total Cost": starter_shingles_cost
        })

    # 7. Extreme Weatherproofing Package
    if foundation_type == "Concrete Slab":
        # Sill sealer foam gasket
        lumber_bom.append({
            "Category": "Extreme Weatherproofing",
            "Item Description": "Sill Sealer Foam Gasket (50' Roll)",
            "Qty": 2,
            "Unit Cost": 8.50,
            "Total Cost": 17.00
        })
        # Pre-hung door sill pan
        lumber_bom.append({
            "Category": "Extreme Weatherproofing",
            "Item Description": f"Pre-Hung Door Sill Pan ({'60' if door_width > 36 else '36'}\")",
            "Qty": 1,
            "Unit Cost": 25.00,
            "Total Cost": 25.00
        })

    # General weatherproofing items (flashing, caulk, sweeps)
    lumber_bom.append({
        "Category": "Extreme Weatherproofing",
        "Item Description": "Premium Waterproof Silicone Caulk (Tube)",
        "Qty": 4,
        "Unit Cost": 6.50,
        "Total Cost": 26.00
    })
    lumber_bom.append({
        "Category": "Extreme Weatherproofing",
        "Item Description": "Window & Door Flashing Tape (75' Roll)",
        "Qty": 1,
        "Unit Cost": 22.00,
        "Total Cost": 22.00
    })
    if door_qty > 0:
        lumber_bom.append({
            "Category": "Extreme Weatherproofing",
            "Item Description": "Heavy-Duty Door Weatherstripping & Sweep Kit",
            "Qty": door_qty,
            "Unit Cost": 18.00,
            "Total Cost": door_qty * 18.00
        })

    # 8. Concrete Slab Subbase, Ready-Mix, Fiber Reinforcement, Forms, Vapor Barrier
    if foundation_type == "Concrete Slab":
        # Volume calculations
        # 1. Main slab volume (yards)
        pad_w = W - 1.0 if slab_sizing == "Pro-Builder Offset (-1/2\" all around)" else W
        pad_l = L - 1.0 if slab_sizing == "Pro-Builder Offset (-1/2\" all around)" else L
        main_vol_cuyd = (pad_w * pad_l * float(slab_thickness)) / 46656.0 # 12^3 * 27 = 46656

        # 2. Apron volume (yards)
        apron_depth_in = apron_depth_ft * 12.0
        apron_dz = max(1.0, float(slab_thickness) - 2.0)
        apron_vol_cuyd = (W * apron_depth_in * apron_dz) / 46656.0 if apron_depth_in > 0 else 0.0

        total_concrete_cuyd = (main_vol_cuyd + apron_vol_cuyd) * 1.10 # 10% waste
        concrete_qty_ordered = max(0.5, round(total_concrete_cuyd * 2.0) / 2.0) # round to nearest 0.5 yard

        lumber_bom.append({
            "Category": "Foundation & Base",
            "Item Description": (
                f"Ready-Mix Concrete (4000 PSI w/ synthetic microfiber, cu yd) - {slab_thickness}\" slab"
            ),
            "Qty": concrete_qty_ordered,
            "Unit Cost": prices.price_ready_mix_yard,
            "Total Cost": concrete_qty_ordered * prices.price_ready_mix_yard
        })

        if prices.include_fiber_in_concrete and prices.price_fiber_per_cu_yd > 0:
            lumber_bom.append({
                "Category": "Foundation & Base",
                "Item Description": synthetic_fiber_bom_description(),
                "Qty": concrete_qty_ordered,
                "Unit Cost": prices.price_fiber_per_cu_yd,
                "Total Cost": concrete_qty_ordered * prices.price_fiber_per_cu_yd
            })

        if prices.price_concrete_delivery > 0:
            lumber_bom.append({
                "Category": "Foundation & Base",
                "Item Description": "Ready-Mix Concrete Truck Delivery & Short-Load Fee",
                "Qty": 1,
                "Unit Cost": prices.price_concrete_delivery,
                "Total Cost": prices.price_concrete_delivery
            })

        # Gravel sub-base (4\" deep base)
        total_pad_l = L + apron_depth_in
        gravel_cuyd = (W * total_pad_l * 4.0) / 46656.0
        gravel_tons = max(0.5, round(gravel_cuyd * 1.35 * 2.0) / 2.0) # 1.35 tons per yard, round to nearest 0.5 ton

        lumber_bom.append({
            "Category": "Foundation & Base",
            "Item Description": "Crushed Gravel Base (3/4\" Minus, tons) - 4\" deep",
            "Qty": gravel_tons,
            "Unit Cost": prices.price_gravel_ton,
            "Total Cost": gravel_tons * prices.price_gravel_ton
        })

        if prices.include_plate_compactor:
            lumber_bom.append({
                "Category": "Foundation & Base",
                "Item Description": "Plate Compactor Rental (Gravel Base, 1 day)",
                "Qty": 1,
                "Unit Cost": prices.price_plate_compactor_rental,
                "Total Cost": prices.price_plate_compactor_rental
            })

        if prices.include_pump_truck:
            lumber_bom.append({
                "Category": "Foundation & Base",
                "Item Description": "Concrete Pump Truck Fee (Optional)",
                "Qty": 1,
                "Unit Cost": prices.price_pump_truck_fee,
                "Total Cost": prices.price_pump_truck_fee
            })

        # Vapor Barrier
        lumber_bom.append({
            "Category": "Foundation & Base",
            "Item Description": "10-Mil Poly Vapor Barrier (10'x100' Roll)",
            "Qty": 1,
            "Unit Cost": prices.price_vapor_barrier,
            "Total Cost": prices.price_vapor_barrier
        })

        # Form boards (2x6x16')
        perimeter_ft = 2.0 * (width_ft + length_ft + apron_depth_ft)
        form_boards_qty = math.ceil(perimeter_ft / 16.0)
        lumber_bom.append({
            "Category": "Foundation & Base",
            "Item Description": "2x6x16' Wood Form Boards (Perimeter)",
            "Qty": form_boards_qty,
            "Unit Cost": prices.price_2x6_16,
            "Total Cost": form_boards_qty * prices.price_2x6_16
        })

        # Slab excavation and site preparation labor & equipment
        if prices.include_diy_labor and prices.price_slab_excavation > 0:
            lumber_bom.append({
                "Category": "Foundation Labor",
                "Item Description": "Slab Excavation & Site Prep (Labor & Equipment)",
                "Qty": 1,
                "Unit Cost": prices.price_slab_excavation,
                "Total Cost": prices.price_slab_excavation
            })

        # Pouring & finishing labor
        if prices.include_diy_labor and prices.price_slab_finishing_sqft > 0:
            pad_area_sqft = width_ft * (length_ft + apron_depth_ft)
            lumber_bom.append({
                "Category": "Foundation Labor",
                "Item Description": f"Concrete Pouring & Finishing Labor ({pad_area_sqft:.0f} sq ft)",
                "Qty": pad_area_sqft,
                "Unit Cost": prices.price_slab_finishing_sqft,
                "Total Cost": pad_area_sqft * prices.price_slab_finishing_sqft
            })

    # 9. Insulation & Interior Finish
    if interior_finish != "None":
        wall_area_sqft, ceiling_area_sqft = _interior_surface_areas(
            config, door_qty, window_qty,
        )
        wall_ins_rolls = math.ceil(wall_area_sqft / 40.0)
        roof_ins_rolls = math.ceil(ceiling_area_sqft / 40.0)

        lumber_bom.append({
            "Category": "Insulation & Interior Finish",
            "Item Description": "R-13 Fiberglass Insulation Roll (Walls)",
            "Qty": wall_ins_rolls,
            "Unit Cost": prices.price_wall_insulation,
            "Total Cost": wall_ins_rolls * prices.price_wall_insulation
        })

        lumber_bom.append({
            "Category": "Insulation & Interior Finish",
            "Item Description": "R-19 Fiberglass Insulation Roll (Ceiling)",
            "Qty": roof_ins_rolls,
            "Unit Cost": prices.price_roof_insulation,
            "Total Cost": roof_ins_rolls * prices.price_roof_insulation
        })

        if "Drywall" in interior_finish:
            drywall_sheets = math.ceil((wall_area_sqft + ceiling_area_sqft) / 32.0)
            lumber_bom.append({
                "Category": "Insulation & Interior Finish",
                "Item Description": "1/2\" Drywall Sheet (4'x8')",
                "Qty": drywall_sheets,
                "Unit Cost": prices.price_drywall_sheet,
                "Total Cost": drywall_sheets * prices.price_drywall_sheet
            })
            lumber_bom.append({
                "Category": "Insulation & Interior Finish",
                "Item Description": "Drywall Joint Compound & Tape Pack",
                "Qty": 1,
                "Unit Cost": prices.price_drywall_supplies,
                "Total Cost": prices.price_drywall_supplies
            })
        elif "Shiplap" in interior_finish:
            shiplap_sqft = math.ceil((wall_area_sqft + ceiling_area_sqft) * 1.15)
            lumber_bom.append({
                "Category": "Insulation & Interior Finish",
                "Item Description": "Pine Shiplap Planks (sq ft)",
                "Qty": shiplap_sqft,
                "Unit Cost": prices.price_shiplap_sqft,
                "Total Cost": shiplap_sqft * prices.price_shiplap_sqft
            })
        elif "Plywood" in interior_finish:
            plywood_sheets = math.ceil((wall_area_sqft + ceiling_area_sqft) / 32.0)
            lumber_bom.append({
                "Category": "Insulation & Interior Finish",
                "Item Description": "1/2\" Sanded Plywood Finish Panel (4'x8')",
                "Qty": plywood_sheets,
                "Unit Cost": prices.price_sanded_plywood,
                "Total Cost": plywood_sheets * prices.price_sanded_plywood
            })

    lumber_bom.extend(build_electrical_bom(config))

    if enclosed_eaves:
        if roof_style == "Lean-To":
            soffit_sqft = ((W + 24.0) * (front_overhang_in + overhang_in) / 144.0) + (2.0 * L * 12.0 / 144.0)
        else:
            soffit_sqft = 2.0 * (L + front_overhang_in + overhang_in) * (overhang_in + 12.0) / 144.0
        soffit_sqft = math.ceil(soffit_sqft)
        lumber_bom.append({
            "Category": "Finishing & Trim",
            "Item Description": "Vinyl Soffit Panel Material (sq ft)",
            "Qty": soffit_sqft,
            "Unit Cost": prices.price_soffit_sqft,
            "Total Cost": soffit_sqft * prices.price_soffit_sqft,
        })

# 10. Project Logistics & DIY Fees
    if prices.price_lumber_delivery > 0:
        lumber_bom.append({
            "Category": "Logistics & Tooling",
            "Item Description": "Lumber Yard Materials Delivery Fee",
            "Qty": 1,
            "Unit Cost": prices.price_lumber_delivery,
            "Total Cost": prices.price_lumber_delivery
        })

    if prices.include_gutters:
        # Estimate gutter length for Lean-To (typically low side eave length L)
        # For Gable style, gutters on both eave sides = 2 * L
        gutter_len_ft = 2.0 * length_ft if roof_style == "Gable" else length_ft
        # Vinyl gutter run materials cost (~$2.50 per linear foot for gutter, downspouts, elbows, brackets)
        gutter_unit_cost = 2.50
        gutter_total = max(30.00, gutter_len_ft * gutter_unit_cost + 40.00) # baseline includes downspouts/elbows/corners
        lumber_bom.append({
            "Category": "Logistics & Tooling",
            "Item Description": f"Vinyl Rain Gutter & Downspout System ({gutter_len_ft:.0f} ft)",
            "Qty": gutter_len_ft,
            "Unit Cost": gutter_total / gutter_len_ft,
            "Total Cost": gutter_total
        })

    if prices.price_dumpster_disposal > 0:
        lumber_bom.append({
            "Category": "Logistics & Tooling",
            "Item Description": "Dirt & Scrap Disposal Dumpster / Hauling",
            "Qty": 1,
            "Unit Cost": prices.price_dumpster_disposal,
            "Total Cost": prices.price_dumpster_disposal
        })

    if prices.price_diy_tools > 0:
        lumber_bom.append({
            "Category": "Logistics & Tooling",
            "Item Description": "DIY Tooling & Consumables Allowance (Brushes, nails, blade, tape)",
            "Qty": 1,
            "Unit Cost": prices.price_diy_tools,
            "Total Cost": prices.price_diy_tools
        })

    for row in lumber_bom:
        if "Item ID" not in row:
            row["Item ID"] = f"{row['Category']}|{row['Item Description']}"

    meta = {
        "total_bolts": total_bolts,
        "lumber_counts": lumber_counts,
        "packing_results": packing_results,
        "raw_cut_list": raw_cut_list,
        "total_plywood_sheets": total_plywood_sheets,
        "wall_sheets": wall_sheets,
        "roof_sheets": roof_sheets,
        "floor_sheets": floor_sheets,
        "total_roof_area_sq_ft": total_roof_area_sq_ft,
        "total_wall_sheathing_sq_ft": total_wall_sheathing_sq_ft,
    }
    return lumber_bom, meta
