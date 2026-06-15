"""Exterior siding panel layout and cut planning.

Stock is nominal 4×8 T1-11: SHEET_W = 48\" and SHEET_H = 96\" (inches).
Layout uses a fixed 48\" column grid and 96\" courses. No panel edge may exceed
those module limits on horizontal run or vertical rise (except a slope-following
top edge on a rip whose bottom course is still ≤96\").
Finished-mode quads use flush abutting coordinates; seams are drawn only via
``panel_seam_lines`` wireframe in render.py, not by separating panel geometry.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from config import ShedConfig

# Nominal 4×8 sheet size (inches). All layout and geometry use these limits.
SHEET_W = 48.0
SHEET_H = 96.0


@dataclass
class SidingCut:
    label: str
    width_in: float
    height_in: float
    cut_type: str  # full, rip, cutout
    notes: str = ""
    wall_name: str = ""
    span0: float = 0.0
    span1: float = 0.0
    z0: float = 0.0
    z_top0: float = 0.0
    z_top1: float = 0.0


@dataclass
class WallSidingLayout:
    wall_name: str
    wall_width_in: float
    wall_height_in: float
    full_sheets: int = 0
    rips: int = 0
    cuts: List[SidingCut] = field(default_factory=list)
    schematic: str = ""

    @property
    def total_pieces(self) -> int:
        return len(self.cuts)


def _height_at_y(config: ShedConfig, y: float) -> float:
    if config.roof_style == "Lean-To":
        return config.H + config.Rise - y * (config.Rise / config.L)
    return config.H


def _column_spans(span_in: float) -> list[tuple[float, float]]:
    """Fixed 48\" column grid along a wall span (last column may be shorter)."""
    spans: list[tuple[float, float]] = []
    s = 0.0
    while s < span_in - 0.01:
        s1 = min(s + SHEET_W, span_in)
        spans.append((s, s1))
        s += SHEET_W
    return spans


def _rects_overlap(a: tuple, b: dict) -> bool:
    s0, s1, z0, z1 = a
    return b["x0"] < s1 and b["x1"] > s0 and b["z0"] < z1 and b["z1"] > z0


def _subtract_cutout(region: tuple, hole: dict) -> list[tuple]:
    """Split a rectangular region around one cutout hole."""
    s0, s1, z0, z1 = region
    hs0, hs1, hz0, hz1 = hole["x0"], hole["x1"], hole["z0"], hole["z1"]
    if not _rects_overlap(region, hole):
        return [region]

    pieces: list[tuple] = []
    if z0 < hz0:
        pieces.append((s0, s1, z0, hz0))
    if z1 > hz1:
        pieces.append((s0, s1, hz1, z1))
    mid_z0, mid_z1 = max(z0, hz0), min(z1, hz1)
    if mid_z1 > mid_z0:
        if s0 < hs0:
            pieces.append((s0, hs0, mid_z0, mid_z1))
        if s1 > hs1:
            pieces.append((hs1, s1, mid_z0, mid_z1))
    return pieces


def _apply_cutouts(
    rects: list[tuple],
    cutouts: Optional[list[dict]],
) -> list[tuple]:
    """Remove opening holes from a list of axis-aligned wall rectangles."""
    for hole in cutouts or []:
        next_rects: list[tuple] = []
        for rect in rects:
            next_rects.extend(_subtract_cutout(rect, hole))
        rects = next_rects
    return [r for r in rects if r[1] > r[0] + 0.01 and r[3] > r[2] + 0.01]


def _classify_cut(piece_w: float, effective_h: float) -> str:
    if piece_w >= SHEET_W - 0.5 and effective_h >= SHEET_H - 0.5:
        return "full"
    return "rip"


def _layout_wall(
    wall_name: str,
    span_in: float,
    height_fn: Callable[[float], float],
    cutouts: Optional[list[dict]] = None,
    sloped_top: bool = False,
) -> WallSidingLayout:
    """Lay out 4×8 T1-11 on a wall using a fixed 48\" column × 96\" course grid."""
    wall_height = height_fn(span_in / 2.0)
    layout = WallSidingLayout(
        wall_name=wall_name,
        wall_width_in=span_in,
        wall_height_in=wall_height,
    )
    schematic_lines = [f"{wall_name} ({span_in:.0f}\" wide)", ""]

    piece_idx = 0
    for s_left, s_right in _column_spans(span_in):
        col_h = max(height_fn(s_left), height_fn(s_right)) if sloped_top else wall_height
        rows = max(1, math.ceil(col_h / SHEET_H))

        for row in range(rows):
            z_base = row * SHEET_H
            z_course_top = min((row + 1) * SHEET_H, col_h)
            if z_course_top <= z_base + 0.01:
                continue

            cell_rects = _apply_cutouts(
                [(s_left, s_right, z_base, z_course_top)],
                cutouts,
            )

            for rs0, rs1, rz0, rz1 in cell_rects:
                piece_w = rs1 - rs0
                if piece_w <= 0.01:
                    continue

                if sloped_top:
                    top_left = height_fn(rs0)
                    top_right = height_fn(rs1)
                    z_top0 = min(rz1, top_left)
                    z_top1 = min(rz1, top_right)
                    # Skip only when the course bottom is at/above the slope everywhere
                    # (use max, not min — back can be 96" while front still needs fill).
                    if rz0 >= max(top_left, top_right) - 0.01:
                        continue
                    effective_h = (z_top0 + z_top1) / 2.0 - rz0
                else:
                    z_top0 = z_top1 = rz1
                    effective_h = rz1 - rz0

                if effective_h <= 0.01:
                    continue

                cut_type = _classify_cut(piece_w, effective_h)
                notes: list[str] = []
                if sloped_top and abs(z_top0 - z_top1) > 0.5:
                    notes.append("slope top")
                if cut_type == "rip" and not notes:
                    notes.append("rip to width/height")
                elif cut_type == "full":
                    notes.append("full sheet")

                label = f"P{piece_idx + 1}"
                cut = SidingCut(
                    label=label,
                    width_in=round(piece_w, 1),
                    height_in=round(effective_h, 1),
                    cut_type=cut_type,
                    notes=", ".join(notes),
                    wall_name=wall_name,
                    span0=rs0,
                    span1=rs1,
                    z0=rz0,
                    z_top0=z_top0,
                    z_top1=z_top1,
                )
                layout.cuts.append(cut)
                if cut_type == "full":
                    layout.full_sheets += 1
                else:
                    layout.rips += 1
                schematic_lines.append(
                    f"  [{label}] {piece_w:.0f}\"×{effective_h:.0f}\" — {cut.notes}"
                )
                piece_idx += 1

    layout.schematic = "\n".join(schematic_lines)
    return layout


def compute_siding_layouts(config: ShedConfig) -> list[WallSidingLayout]:
    """Compute per-wall siding sheet layout for assembly planning."""
    W, L, H = config.W, config.L, config.H
    layouts: list[WallSidingLayout] = []

    front_h = H + config.Rise if config.roof_style == "Lean-To" else H
    door_cutouts = None
    if config.door_valid:
        door_cutouts = [
            {
                "x0": config.door_offset - (config.door_width + 2) / 2,
                "x1": config.door_offset + (config.door_width + 2) / 2,
                "z0": 0,
                "z1": config.door_height + 2,
                "label": "door cutout",
            }
        ]
    layouts.append(
        _layout_wall("Front Wall", W, lambda _y: front_h, cutouts=door_cutouts)
    )

    layouts.append(_layout_wall("Back Wall", W, lambda _y: H))

    win_cutouts = None
    if config.window_valid:
        w_ro = config.window_width + 2
        win_cutouts = [
            {
                "x0": config.window_offset - w_ro / 2,
                "x1": config.window_offset + w_ro / 2,
                "z0": config.window_sill_height,
                "z1": config.window_sill_height + config.window_height + 2,
                "label": "window cutout",
            }
        ]

    layouts.append(
        _layout_wall(
            "Left Wall",
            L,
            lambda y: _height_at_y(config, y),
            cutouts=win_cutouts,
            sloped_top=config.roof_style == "Lean-To",
        )
    )
    layouts.append(
        _layout_wall(
            "Right Wall",
            L,
            lambda y: _height_at_y(config, y),
            sloped_top=config.roof_style == "Lean-To",
        )
    )
    return layouts


def total_siding_pieces(layouts: list[WallSidingLayout]) -> int:
    return sum(layout.total_pieces for layout in layouts)


def count_wall_siding_sheets(config: ShedConfig) -> int:
    """Total T1-11 pieces (layout panels + gable triangles) for BOM."""
    layouts = compute_siding_layouts(config)
    count = total_siding_pieces(layouts)
    if config.roof_style == "Gable":
        rise = (config.W / 2.0) * (config.pitch / 12.0)
        gable_area_sq_ft = 2.0 * (config.W * rise / 2.0) / 144.0
        count += math.ceil(gable_area_sq_ft / 32.0)
    return count


def layouts_to_table_rows(layouts: list[WallSidingLayout]) -> list[dict]:
    rows = []
    for wall in layouts:
        rows.append(
            {
                "Wall": wall.wall_name,
                "Full 4×8 Sheets": wall.full_sheets,
                "Rips / Partial": wall.rips,
                "Total Pieces": wall.total_pieces,
            }
        )
        for cut in wall.cuts:
            rows.append(
                {
                    "Wall": f"  {cut.label}",
                    "Full 4×8 Sheets": cut.cut_type,
                    "Rips / Partial": f'{cut.width_in}" × {cut.height_in}"',
                    "Total Pieces": cut.notes,
                }
            )
    return rows


def panel_seam_lines_from_quad(p1: list, p2: list, p3: list, p4: list) -> list[tuple]:
    """Return the four perimeter edges of a siding quad for wireframe seam rendering."""
    corners = (p1, p2, p3, p4)
    return [
        (corners[i], corners[(i + 1) % 4])
        for i in range(4)
    ]


def build_siding_panels(
    config: ShedConfig,
    layouts: Optional[list[WallSidingLayout]] = None,
) -> list[dict]:
    """Build finished-mode siding as individual 48\"-module quads (corners in inches)."""
    if layouts is None:
        layouts = compute_siding_layouts(config)

    W, L = config.W, config.L
    y_front = 0.25
    y_back = L - 0.25
    left_x = 0.25
    right_x = W - 0.25
    elements: list[dict] = []

    for layout in layouts:
        wall = layout.wall_name
        for cut in layout.cuts:
            # Use layout spans flush; shared edges meet exactly (no seam-gap inset).
            s0, s1 = cut.span0, cut.span1
            name_suffix = "full" if cut.cut_type == "full" else "rip"
            el: dict = {
                "name": f"{wall} Siding {cut.label} ({name_suffix})",
                "cat": "Siding",
                "type": "quad",
                "color": "burlywood",
                "size": "Siding Panel",
            }

            if wall == "Front Wall":
                el["p1"] = [s0, y_front, cut.z0]
                el["p2"] = [s1, y_front, cut.z0]
                el["p3"] = [s1, y_front, cut.z_top1]
                el["p4"] = [s0, y_front, cut.z_top0]
            elif wall == "Back Wall":
                el["p1"] = [s1, y_back, cut.z0]
                el["p2"] = [s0, y_back, cut.z0]
                el["p3"] = [s0, y_back, cut.z_top0]
                el["p4"] = [s1, y_back, cut.z_top1]
            elif wall == "Left Wall":
                el["p1"] = [left_x, s0, cut.z0]
                el["p2"] = [left_x, s1, cut.z0]
                el["p3"] = [left_x, s1, cut.z_top1]
                el["p4"] = [left_x, s0, cut.z_top0]
            else:  # Right Wall
                el["p1"] = [right_x, s1, cut.z0]
                el["p2"] = [right_x, s0, cut.z0]
                el["p3"] = [right_x, s0, cut.z_top0]
                el["p4"] = [right_x, s1, cut.z_top1]
            el["panel_seam_lines"] = panel_seam_lines_from_quad(
                el["p1"], el["p2"], el["p3"], el["p4"]
            )
            elements.append(el)

    if config.roof_style == "Gable":
        rise = W / 2.0 * (config.pitch / 12.0)
        for wall_label, y_pos in (("Front", y_front), ("Back", y_back)):
            elements.append(
                {
                    "name": f"{wall_label} Gable Siding",
                    "cat": "Siding",
                    "type": "triangle",
                    "p1": [left_x, y_pos, config.H],
                    "p2": [right_x, y_pos, config.H],
                    "p3": [W / 2, y_pos, config.H + rise],
                    "color": "burlywood",
                    "size": "Siding Panel",
                }
            )

    return elements


def layouts_to_geometry_elements(
    config: ShedConfig,
    layouts: Optional[list[WallSidingLayout]] = None,
) -> list[dict]:
    """Backward-compatible alias for :func:`build_siding_panels`."""
    return build_siding_panels(config, layouts)
