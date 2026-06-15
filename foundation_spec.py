"""Concrete contractor specification derived from ShedConfig."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from geometry import get_bolt_offsets

if TYPE_CHECKING:
    from config import ShedConfig

PRO_BUILDER_SIZING = 'Pro-Builder Offset (-1/2" all around)'
STEP_DOWN_IN = 2.0
APRON_SLOPE_IN_PER_FT = 0.25
FIBER_DOSAGE_LB_PER_CUYD_MIN = 1.0
FIBER_DOSAGE_LB_PER_CUYD = 1.5
EDGE_COVER_IN = 3.0
GRAVEL_DEPTH_IN = 4.0
CONCRETE_WASTE_FACTOR = 1.10
CUIN_PER_CUYD = 46656.0  # 12^3 * 27
GRAVEL_TONS_PER_CUYD = 1.35


def synthetic_fiber_bom_description() -> str:
    """BOM line text for plant-added synthetic microfiber surcharge."""
    return (
        f"Synthetic Fiber Reinforcement Surcharge ({FIBER_DOSAGE_LB_PER_CUYD:.1f} lb/yd³, "
        "plant-added microfiber — Fibermesh-type)"
    )


def _pad_dimensions(config: ShedConfig) -> tuple[float, float]:
    """Raised shed pad width/length in inches (may be inset for pro-builder)."""
    pad_w = config.W - 1.0 if config.slab_sizing == PRO_BUILDER_SIZING else config.W
    pad_l = config.L - 1.0 if config.slab_sizing == PRO_BUILDER_SIZING else config.L
    return pad_w, pad_l


def compute_anchor_bolt_schedule(config: ShedConfig) -> list[dict[str, Any]]:
    """IRC-style J-bolt positions on raised shed zone sole plates only."""
    if config.foundation_type != "Concrete Slab":
        return []

    W = config.W
    L = config.L
    back_y = L - 1.75
    front_y = 1.75
    left_x = 1.75
    right_x = W - 1.75
    schedule: list[dict[str, Any]] = []

    # Back wall
    for offset in get_bolt_offsets(W - 7.0):
        schedule.append({
            "wall": "Back",
            "segment": "Full plate",
            "along_plate_in": round(offset, 3),
            "x_in": round(3.5 + offset, 3),
            "y_in": round(back_y, 3),
        })

    # Front wall (door opening splits sole plate)
    if config.door_valid:
        ro_w = config.door_width + 2.0
        d_left = config.door_offset - ro_w / 2.0
        d_right = config.door_offset + ro_w / 2.0
        left_len = d_left - 3.5
        right_len = W - 3.5 - d_right
        if left_len > 0:
            for offset in get_bolt_offsets(left_len):
                schedule.append({
                    "wall": "Front",
                    "segment": "Left of door",
                    "along_plate_in": round(offset, 3),
                    "x_in": round(3.5 + offset, 3),
                    "y_in": round(front_y, 3),
                })
        if right_len > 0:
            for offset in get_bolt_offsets(right_len):
                schedule.append({
                    "wall": "Front",
                    "segment": "Right of door",
                    "along_plate_in": round(offset, 3),
                    "x_in": round(d_right + offset, 3),
                    "y_in": round(front_y, 3),
                })
    else:
        for offset in get_bolt_offsets(W - 7.0):
            schedule.append({
                "wall": "Front",
                "segment": "Full plate",
                "along_plate_in": round(offset, 3),
                "x_in": round(3.5 + offset, 3),
                "y_in": round(front_y, 3),
            })

    # Side walls
    for wall, x in [("Left", left_x), ("Right", right_x)]:
        for offset in get_bolt_offsets(L):
            schedule.append({
                "wall": wall,
                "segment": "Full plate",
                "along_plate_in": round(offset, 3),
                "x_in": round(x, 3),
                "y_in": round(offset, 3),
            })

    return schedule


def compute_foundation_spec(config: ShedConfig) -> dict[str, Any]:
    """All numeric and structured fields for the concrete contractor spec."""
    W, L = config.W, config.L
    width_ft = config.width_ft
    length_ft = config.length_ft
    apron_ft = config.apron_depth_ft
    apron_in = config.apron_depth_in
    slab_in = float(config.slab_thickness)
    pad_w, pad_l = _pad_dimensions(config)

    apron_thickness_in = max(1.0, slab_in - STEP_DOWN_IN)
    total_length_ft = length_ft + apron_ft
    total_pour_sqft = width_ft * total_length_ft
    raised_sqft = width_ft * length_ft
    apron_sqft = width_ft * apron_ft if apron_ft > 0 else 0.0

    main_vol_cuyd = (pad_w * pad_l * slab_in) / CUIN_PER_CUYD
    apron_vol_cuyd = (W * apron_in * apron_thickness_in) / CUIN_PER_CUYD if apron_in > 0 else 0.0
    concrete_cuyd_raw = (main_vol_cuyd + apron_vol_cuyd) * CONCRETE_WASTE_FACTOR
    concrete_cuyd_ordered = max(0.5, round(concrete_cuyd_raw * 2.0) / 2.0)

    gravel_cuyd = (W * (L + apron_in) * GRAVEL_DEPTH_IN) / CUIN_PER_CUYD
    gravel_tons = max(0.5, round(gravel_cuyd * GRAVEL_TONS_PER_CUYD * 2.0) / 2.0)

    perimeter_ft = 2.0 * (width_ft + length_ft + apron_ft)
    form_boards_16ft = math.ceil(perimeter_ft / 16.0)

    bolt_schedule = compute_anchor_bolt_schedule(config)
    j_bolt_count = len(bolt_schedule)

    form_height_rec = "2×6 (5-1/2\" nominal)" if slab_in <= 4 else "2×8 (7-1/4\" nominal) recommended for 6\" pour"

    return {
        "foundation_type": config.foundation_type,
        "roof_style": config.roof_style,
        "width_ft": width_ft,
        "length_ft": length_ft,
        "apron_depth_ft": apron_ft,
        "total_pour_width_ft": width_ft,
        "total_pour_length_ft": total_length_ft,
        "total_pour_sqft": total_pour_sqft,
        "raised_zone_width_ft": width_ft,
        "raised_zone_length_ft": length_ft,
        "raised_zone_sqft": raised_sqft,
        "apron_width_ft": width_ft,
        "apron_depth_ft_nominal": apron_ft,
        "apron_sqft": apron_sqft,
        "slab_thickness_in": int(slab_in),
        "apron_thickness_in": apron_thickness_in,
        "step_down_in": STEP_DOWN_IN,
        "slab_sizing": config.slab_sizing,
        "pad_width_in": pad_w,
        "pad_length_in": pad_l,
        "pro_builder_offset": config.slab_sizing == PRO_BUILDER_SIZING,
        "concrete_main_cuyd": round(main_vol_cuyd, 3),
        "concrete_apron_cuyd": round(apron_vol_cuyd, 3),
        "concrete_cuyd_with_waste": round(concrete_cuyd_raw, 2),
        "concrete_cuyd_ordered": concrete_cuyd_ordered,
        "gravel_cuyd": round(gravel_cuyd, 3),
        "gravel_tons": gravel_tons,
        "fiber_dosage_lb_per_cu_yd_min": FIBER_DOSAGE_LB_PER_CUYD_MIN,
        "fiber_dosage_lb_per_cu_yd": FIBER_DOSAGE_LB_PER_CUYD,
        "edge_cover_in": EDGE_COVER_IN,
        "include_fiber": config.prices.include_fiber_in_concrete,
        "perimeter_ft": perimeter_ft,
        "form_boards_16ft": form_boards_16ft,
        "form_height_recommendation": form_height_rec,
        "j_bolt_count": j_bolt_count,
        "j_bolt_size": '1/2" x 10" galvanized',
        "j_bolt_max_spacing_in": 72.0,
        "j_bolt_end_max_in": 12.0,
        "bolt_schedule": bolt_schedule,
        "apron_y_min_in": -apron_in if apron_in > 0 else 0.0,
        "apron_y_max_in": 0.0,
        "raised_y_min_in": 0.0,
        "raised_y_max_in": L,
        "step_bulkhead_y_ft": 0.0,
        "apron_slope_in_per_ft": APRON_SLOPE_IN_PER_FT,
        "shed_zone_top_elev_in": 0.0,
        "apron_top_elev_in": -STEP_DOWN_IN,
        "assumptions": {
            "no_offsite_haul": config.foundation_spec_no_haul,
            "no_offsite_haul_note": config.foundation_spec_no_haul_note,
            "truck_chute_pour": config.foundation_spec_truck_access,
            "owner_setback_confirmation": config.foundation_spec_owner_setback,
        },
    }


def _cross_section_ascii(spec: dict[str, Any]) -> str:
    slab = spec["slab_thickness_in"]
    step = int(spec["step_down_in"])
    apron_t = int(spec["apron_thickness_in"])
    apron_ft = spec["apron_depth_ft_nominal"]
    lines = [
        "Cross-section (looking along width, front/door at left):",
        "",
        "  FRONT (y=0, high wall)          BACK (y=L)",
        "       |                                |",
        f"  +----+{'=' * 8}+                       |",
        f"  | Apron {apron_t}\" | {slab}\" raised shed pad          |",
        f"  +----+{'=' * 8}+                       |",
        f"   {apron_ft}' apron    {spec['length_ft']}' building zone",
        f"   top @ -{step}\"        top @ 0\" (finish floor reference)",
        f"   slope {spec['apron_slope_in_per_ft']}\" / ft away from step",
    ]
    return "\n".join(lines)


def _bolt_table_markdown(schedule: list[dict[str, Any]]) -> str:
    if not schedule:
        return "_No anchor bolts (non-slab foundation)._"
    lines = [
        "| Wall | Segment | Along plate (in) | X (in) | Y (in) |",
        "|------|---------|------------------|--------|--------|",
    ]
    for row in schedule:
        lines.append(
            f"| {row['wall']} | {row['segment']} | {row['along_plate_in']:.1f} "
            f"| {row['x_in']:.1f} | {row['y_in']:.1f} |"
        )
    return "\n".join(lines)


def _assumptions_block(spec: dict[str, Any], markdown: bool) -> str:
    a = spec["assumptions"]
    checks = []
    if a["no_offsite_haul"]:
        note = a["no_offsite_haul_note"].strip()
        line = "No off-site spoil haul/disposal by contractor"
        if note:
            line += f" — {note}" if markdown else f" — {note}"
        checks.append(line)
    if a["truck_chute_pour"]:
        checks.append("Truck access and chute/boom pour assumed on site")
    if a["owner_setback_confirmation"]:
        checks.append("Owner to confirm final setback and property-line clearance")
    if not checks:
        return "None specified."
    if markdown:
        return "\n".join(f"- {c}" for c in checks)
    return "\n".join(f"  [ ] {c}" for c in checks)


def format_foundation_spec_markdown(config: ShedConfig) -> str:
    """Professional markdown specification for a concrete contractor."""
    spec = compute_foundation_spec(config)
    if config.foundation_type != "Concrete Slab":
        return (
            "# Foundation Specification\n\n"
            f"Current foundation type is **{config.foundation_type}**. "
            "Switch to **Concrete Slab** in the sidebar to generate a slab pour spec."
        )

    pad_note = ""
    if spec["pro_builder_offset"]:
        pad_note = (
            f"\n- **Pro-builder inset:** poured raised pad "
            f"**{spec['pad_width_in']:.0f}\" × {spec['pad_length_in']:.0f}\"** "
            f"(-1/2\" all around vs. {spec['width_ft']}' × {spec['length_ft']}' nominal)"
        )

    apron_geo = (
        f"- **Apron direction:** extends from **y = 0** (front/high wall) toward "
        f"**negative Y** to **y = −{spec['apron_depth_ft']}′** "
        f"({spec['apron_depth_ft']}' × {spec['width_ft']}' lower pad)\n"
        f"- **Step bulkhead:** vertical bulkhead at **y = 0** (apron ↔ raised zone boundary)"
    )

    return f"""# Concrete Foundation Specification

**Project:** {spec['width_ft']}' × {spec['length_ft']}' {spec['roof_style']} accessory structure  
**Deliverable:** Monolithic stepped slab with optional front apron — planning document only (not stamped).

---

## 1. Project Summary

| Item | Value |
|------|-------|
| Nominal total pour footprint | **{spec['total_pour_width_ft']}' W × {spec['total_pour_length_ft']}' L** ({spec['total_pour_sqft']:.0f} sq ft) |
| Raised building zone | **{spec['raised_zone_width_ft']}' × {spec['raised_zone_length_ft']}'** @ **{spec['slab_thickness_in']}\"** thick |
| Lower front apron | **{spec['apron_width_ft']}' × {spec['apron_depth_ft_nominal']}'** @ **{spec['apron_thickness_in']:.0f}\"** thick |
| Step-down (apron below raised top) | **{spec['step_down_in']:.0f}\"** |
| Slab thickness (raised zone) | **{spec['slab_thickness_in']}\"** |
| Slab sizing mode | {spec['slab_sizing']}{pad_note} |
| Estimated ready-mix | **{spec['concrete_cuyd_with_waste']:.2f} cu yd** (incl. 10% waste) → order **{spec['concrete_cuyd_ordered']:.1f} yd** |
| Gravel base (4\" compacted) | **{spec['gravel_tons']:.1f} tons** |
| Synthetic microfiber (plant-added) | **{spec['fiber_dosage_lb_per_cu_yd_min']:.1f}–{spec['fiber_dosage_lb_per_cu_yd']:.1f} lb/yd³** — confirm with batch plant |
| Anchor J-bolts | **{spec['j_bolt_count']}** @ {spec['j_bolt_size']} |

{apron_geo}

**Coordinate system:** Origin at front-left corner of pour; **+X** = width toward right; **+Y** = depth toward back (low wall on lean-to). Front/door wall at **y ≈ 0** (high side).

---

## 2. Elevations & Step

| Surface | Elevation (ref.) |
|---------|----------------|
| Raised shed zone top (finish floor / top of slab) | **0\"** |
| Apron top at step (y = 0) | **−{spec['step_down_in']:.0f}\"** |
| Apron outer edge (y = −{spec['apron_depth_ft']}' ) | **−{spec['step_down_in']:.0f}\"** + slope |

- **Apron drainage slope:** **{spec['apron_slope_in_per_ft']}\" per foot** away from the step (toward negative Y / front yard).
- Apron is **not** part of the anchor-bolt zone.

```
{_cross_section_ascii(spec)}
```

---

## 3. Formwork

- **Perimeter:** **{spec['perimeter_ft']:.0f} linear ft** (includes apron front edge).
- **Form lumber:** **{spec['form_boards_16ft']}** pcs **2×6×16'** (or equivalent); height: **{spec['form_height_recommendation']}**.
- **Step bulkhead:** Install vertical bulkhead at **y = 0** separating {spec['slab_thickness_in']}\" raised pour from {spec['apron_thickness_in']:.0f}\" apron pour.
- Align raised pad edges with building footprint; apron forms full width **{spec['width_ft']}'**.

---

## 4. Reinforcement

- **Type:** Synthetic **microfiber** reinforcement added at the **ready-mix plant** (polypropylene monofilament, Fibermesh-type).
- **Dosage:** Typical **{spec['fiber_dosage_lb_per_cu_yd_min']:.1f}–{spec['fiber_dosage_lb_per_cu_yd']:.1f} lb per cubic yard** for shrinkage-crack control.
- **Scope:** Acceptable for **{spec['slab_thickness_in']}\" monolithic shed slab on grade** with compacted gravel base — **not** a substitute for structural steel in heavy structural beams or thickened edge footings.
- **Edge cover:** **{spec['edge_cover_in']:.0f}\"** minimum cover at slab edges; maintain vapor barrier under slab.
- **Control joints:** Saw-cut or tooled control joints optional per local practice (typically at ~1.5× slab thickness spacing).
- **Vapor barrier:** 10-mil poly under entire footprint before pour.
- **Contractor:** Confirm **fiber mesh / Fibermesh** with batch plant when ordering **{spec['concrete_cuyd_ordered']:.1f} yd** of 4000 PSI exterior mix.

---

## 5. Anchor Bolts (J-Bolts)

- **Size:** {spec['j_bolt_size']}.
- **Code pattern (IRC-style):** within **{spec['j_bolt_end_max_in']:.0f}\"** of plate ends; max **{spec['j_bolt_max_spacing_in']:.0f}\"** on-center elsewhere.
- **Location:** **Raised {spec['raised_zone_width_ft']}' × {spec['raised_zone_length_ft']}' zone only** — **no bolts in apron**.
- **Projection:** Coordinate with owner/builder on thread projection above sole plate (typically ~1\" to 1-1/4\").

{_bolt_table_markdown(spec['bolt_schedule'])}

---

## 6. Finish & Cure

- **Raised zone:** Float/trowel finish where walls bear; acceptable light broom elsewhere if covered by framing.
- **Apron & exposed edges:** **Broom finish** for slip resistance.
- **Cure:** Minimum **7 days** moist cure before structural loads / framing delivery.
- **J-bolt alignment:** Verify bolt locations against wall layout before concrete sets.

---

## 7. Exclusions & Site Assumptions

{_assumptions_block(spec, markdown=True)}

---

*Generated by Parametric Shed Builder — verify all dimensions in the field before pour.*
"""


def format_foundation_spec_plain(config: ShedConfig) -> str:
    """Email-friendly plain-text specification."""
    spec = compute_foundation_spec(config)
    if config.foundation_type != "Concrete Slab":
        return (
            "FOUNDATION SPECIFICATION\n\n"
            f"Foundation type: {config.foundation_type}. "
            "Select Concrete Slab to generate a pour spec.\n"
        )

    lines = [
        "CONCRETE FOUNDATION SPECIFICATION",
        "=" * 40,
        "",
        f"Structure: {spec['width_ft']}' x {spec['length_ft']}' {spec['roof_style']}",
        "",
        "PROJECT SUMMARY",
        "-" * 20,
        f"Total pour footprint: {spec['total_pour_width_ft']}' W x {spec['total_pour_length_ft']}' L ({spec['total_pour_sqft']:.0f} sq ft)",
        f"Raised building zone: {spec['raised_zone_width_ft']}' x {spec['raised_zone_length_ft']}' @ {spec['slab_thickness_in']}\" thick",
        f"Front apron: {spec['apron_width_ft']}' x {spec['apron_depth_ft_nominal']}' @ {spec['apron_thickness_in']:.0f}\" thick",
        f"Step-down: {spec['step_down_in']:.0f}\" (apron below raised pad top)",
        f"Slab sizing: {spec['slab_sizing']}",
    ]
    if spec["pro_builder_offset"]:
        lines.append(
            f"Poured raised dims: {spec['pad_width_in']:.0f}\" x {spec['pad_length_in']:.0f}\" "
            f"(-1/2\" all around)"
        )
    lines.extend([
        f"Concrete (10% waste): {spec['concrete_cuyd_with_waste']:.2f} cu yd (order {spec['concrete_cuyd_ordered']:.1f} yd)",
        f"Gravel base: {spec['gravel_tons']:.1f} tons (4\" deep)",
        f"Synthetic microfiber: {spec['fiber_dosage_lb_per_cu_yd_min']:.1f}-{spec['fiber_dosage_lb_per_cu_yd']:.1f} lb/yd³ (plant-added)",
        f"J-bolts: {spec['j_bolt_count']} @ {spec['j_bolt_size']}",
        "",
        "GEOMETRY",
        "-" * 20,
        "Front/high wall at y=0. Apron extends y=0 to y=-{0}' (negative Y).".format(
            spec["apron_depth_ft"]
        ),
        "Step bulkhead at y=0.",
        "",
        "ELEVATIONS",
        "-" * 20,
        "Raised zone top: 0\" (finish floor reference)",
        f"Apron top at step: -{spec['step_down_in']:.0f}\"",
        f"Apron slope: {spec['apron_slope_in_per_ft']}\" per foot toward front (negative Y)",
        "",
        _cross_section_ascii(spec),
        "",
        "FORMWORK",
        "-" * 20,
        f"Perimeter: {spec['perimeter_ft']:.0f} lf",
        f"Forms: {spec['form_boards_16ft']} x 2x6x16' ({spec['form_height_recommendation']})",
        "Step bulkhead at y=0 (front edge of raised pad).",
        "",
        "REINFORCEMENT",
        "-" * 20,
        f"Synthetic microfiber @ {spec['fiber_dosage_lb_per_cu_yd_min']:.1f}-{spec['fiber_dosage_lb_per_cu_yd']:.1f} lb/yd³ (plant-added)",
        f"{spec['edge_cover_in']:.0f}\" min edge cover; control joints optional",
        f"Confirm Fibermesh with batch plant when ordering {spec['concrete_cuyd_ordered']:.1f} yd",
        "",
        "ANCHOR BOLTS (raised zone only — not in apron)",
        "-" * 20,
        f"{spec['j_bolt_size']}; <=12\" from ends, <=72\" OC",
        "Coordinate projection height with owner.",
        "",
    ])
    for row in spec["bolt_schedule"]:
        lines.append(
            f"  {row['wall']:5} {row['segment']:16} "
            f"along={row['along_plate_in']:6.1f}\"  x={row['x_in']:6.1f}\"  y={row['y_in']:6.1f}\""
        )
    lines.extend([
        "",
        "FINISH & CURE",
        "-" * 20,
        "Broom finish apron and exposed edges; trowel where needed.",
        "Cure 7 days minimum before load.",
        "",
        "EXCLUSIONS / ASSUMPTIONS",
        "-" * 20,
        _assumptions_block(spec, markdown=False),
        "",
        "---",
        "Planning estimate — verify in field before pour.",
    ])
    return "\n".join(lines)
