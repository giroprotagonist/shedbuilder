"""Shed framing geometry (pure functions)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, List

from siding_layout import build_siding_panels

if TYPE_CHECKING:
    from config import ShedConfig

STUD_FACE_IN = 3.5  # inner face of 2x4 wall from outer edge (inches)
FURNITURE_WALL_INSET = 2.0  # keep meshes off stud faces to avoid z-fighting
FURNITURE_CATEGORIES = frozenset(
    {"Bed Frame", "Bed Mattress", "Pillows", "Nightstand", "Decor"}
)


def get_floor_z(foundation_type: str) -> float:
    """Finished floor elevation: top of sole plate (inches)."""
    return 1.5


def get_interior_bounds(
    width_in: float, length_in: float, inset: float = FURNITURE_WALL_INSET
) -> dict[str, float]:
    """Axis-aligned interior volume inset from stud inner faces (inches)."""
    inner = STUD_FACE_IN + inset
    return {
        "x_min": inner,
        "x_max": width_in - inner,
        "y_min": inner,
        "y_max": length_in - inner,
    }


def _box_extents(el: dict) -> dict[str, float]:
    """Min/max corners for a center-positioned box element."""
    hx, hy, hz = el["dx"] / 2.0, el["dy"] / 2.0, el["dz"] / 2.0
    return {
        "x_min": el["x"] - hx,
        "x_max": el["x"] + hx,
        "y_min": el["y"] - hy,
        "y_max": el["y"] + hy,
        "z_min": el["z"] - hz,
        "z_max": el["z"] + hz,
    }


def _append_furniture_elements(
    elements: list, width_in: float, length_in: float, floor_z: float
) -> None:
    """Place bed + nightstand fully inside the framed interior."""
    ib = get_interior_bounds(width_in, length_in)
    bed_w, bed_d, bed_h = 60.0, 80.0, 8.0
    mattress_h = 10.0
    nightstand_w, nightstand_d, nightstand_h = 18.0, 18.0, 24.0
    gap_for_nightstand = 24.0

    bed_right = ib["x_max"] - gap_for_nightstand
    bed_cx = bed_right - bed_w / 2.0
    bed_cy = ib["y_max"] - bed_d / 2.0

    nightstand_cx = bed_right + gap_for_nightstand / 2.0
    nightstand_cy = ib["y_max"] - nightstand_d / 2.0

    bed_frame_z = floor_z + bed_h / 2.0
    mattress_z = floor_z + bed_h + mattress_h / 2.0

    pillow_w, pillow_d, pillow_h = 24.0, 16.0, 4.0
    head_y = ib["y_max"] - pillow_d / 2.0
    pillow_z = floor_z + bed_h + mattress_h + pillow_h / 2.0
    pillow_lx = bed_cx - 14.0
    pillow_rx = bed_cx + 14.0

    nightstand_z = floor_z + nightstand_h / 2.0
    lamp_base_h, lamp_shade_h = 2.0, 6.0
    lamp_base_z = floor_z + nightstand_h + lamp_base_h / 2.0
    lamp_shade_z = floor_z + nightstand_h + lamp_base_h + lamp_shade_h / 2.0

    elements.append({
        "name": "Queen Bed Frame", "cat": "Bed Frame",
        "x": bed_cx, "y": bed_cy, "z": bed_frame_z,
        "dx": bed_w, "dy": bed_d, "dz": bed_h,
        "color": "sienna", "size": "Queen Frame",
    })
    elements.append({
        "name": "Queen Mattress", "cat": "Bed Mattress",
        "x": bed_cx, "y": bed_cy, "z": mattress_z,
        "dx": bed_w, "dy": bed_d, "dz": mattress_h,
        "color": "whitesmoke", "size": "Queen Mattress",
    })
    elements.append({
        "name": "Pillow (Left)", "cat": "Pillows",
        "x": pillow_lx, "y": head_y, "z": pillow_z,
        "dx": pillow_w, "dy": pillow_d, "dz": pillow_h,
        "color": "ghostwhite", "size": "Pillow",
    })
    elements.append({
        "name": "Pillow (Right)", "cat": "Pillows",
        "x": pillow_rx, "y": head_y, "z": pillow_z,
        "dx": pillow_w, "dy": pillow_d, "dz": pillow_h,
        "color": "ghostwhite", "size": "Pillow",
    })
    elements.append({
        "name": "Nightstand", "cat": "Nightstand",
        "x": nightstand_cx, "y": nightstand_cy, "z": nightstand_z,
        "dx": nightstand_w, "dy": nightstand_d, "dz": nightstand_h,
        "color": "peru", "size": "Nightstand",
    })
    elements.append({
        "name": "Lamp Base", "cat": "Decor",
        "x": nightstand_cx, "y": nightstand_cy, "z": lamp_base_z,
        "dx": 6.0, "dy": 6.0, "dz": lamp_base_h,
        "color": "gold", "size": "Lamp Base",
    })
    elements.append({
        "name": "Lamp Shade", "cat": "Decor",
        "x": nightstand_cx, "y": nightstand_cy, "z": lamp_shade_z,
        "dx": 10.0, "dy": 10.0, "dz": lamp_shade_h,
        "color": "khaki", "size": "Lamp Shade",
    })


def get_bolt_offsets(length: float) -> List[float]:
    """IRC-style anchor bolt spacing along a sole plate length (inches)."""
    if length < 12.0:
        return []
    if length < 24.0:
        return [length / 2.0]
    offsets = [12.0]
    rem = length - 24.0
    if rem > 0:
        num_spaces = math.ceil(rem / 72.0)
        step = rem / num_spaces
        for i in range(1, num_spaces):
            offsets.append(12.0 + i * step)
    offsets.append(length - 12.0)
    return offsets


def calculate_shed_geometry(config: "ShedConfig") -> list:
    """Generate 3D framing/finish element dicts from shed configuration."""
    W = config.W
    L = config.L
    H = config.H
    pitch = config.pitch
    stud_spacing = config.stud_spacing_in
    rafter_spacing = config.rafter_spacing_in
    overhang = config.overhang_in
    door_w = config.door_width
    door_h = config.door_height
    door_off = config.door_offset
    door_val = config.door_valid
    win_w = config.window_width
    win_h = config.window_height
    win_sill = config.window_sill_height
    win_off = config.window_offset
    win_val = config.window_valid
    roof_style = config.roof_style
    foundation_type = config.foundation_type
    show_furniture = config.show_furniture
    apron_depth_in = config.apron_depth_in
    slab_thickness = config.slab_thickness
    slab_sizing = config.slab_sizing
    front_overhang_in = config.front_overhang_in
    enclosed_eaves = config.enclosed_eaves
    rise = L * (pitch / 12.0)
    elements = []

    # 1. FOUNDATION / FLOOR
    if foundation_type == "Wooden Platform on Skids":
        # Skids (4x4 PT)
        elements.append({"name": "Skid (Left)", "cat": "Floor", "x": 6.0, "y": L/2, "z": -1.75 - 5.5, "dx": 3.5, "dy": L, "dz": 3.5, "color": "saddlebrown", "size": "4x4"})
        elements.append({"name": "Skid (Center)", "cat": "Floor", "x": W/2, "y": L/2, "z": -1.75 - 5.5, "dx": 3.5, "dy": L, "dz": 3.5, "color": "saddlebrown", "size": "4x4"})
        elements.append({"name": "Skid (Right)", "cat": "Floor", "x": W - 6.0, "y": L/2, "z": -1.75 - 5.5, "dx": 3.5, "dy": L, "dz": 3.5, "color": "saddlebrown", "size": "4x4"})
        
        # Rim joists (2x6)
        elements.append({"name": "Rim Joist (Left)", "cat": "Floor", "x": 0.75, "y": L/2, "z": -2.75, "dx": 1.5, "dy": L, "dz": 5.5, "color": "peru", "size": "2x6"})
        elements.append({"name": "Rim Joist (Right)", "cat": "Floor", "x": W - 0.75, "y": L/2, "z": -2.75, "dx": 1.5, "dy": L, "dz": 5.5, "color": "peru", "size": "2x6"})
        
        # Inner joists
        joist_y = 0.75
        while joist_y < L - 0.75:
            elements.append({"name": "Floor Joist", "cat": "Floor", "x": W/2, "y": joist_y, "z": -2.75, "dx": W - 3.0, "dy": 1.5, "dz": 5.5, "color": "chocolate", "size": "2x6"})
            joist_y += stud_spacing
        elements.append({"name": "Floor Joist", "cat": "Floor", "x": W/2, "y": L - 0.75, "z": -2.75, "dx": W - 3.0, "dy": 1.5, "dz": 5.5, "color": "chocolate", "size": "2x6"})
        
        # Subfloor Plywood (3/4")
        elements.append({"name": "Subfloor Deck", "cat": "Floor Plate", "x": W/2, "y": L/2, "z": -0.375, "dx": W, "dy": L, "dz": 0.75, "color": "darkkhaki", "size": "Plywood"})
    else:
        # Concrete Slab (Flat pad)
        pad_w = W - 1.0 if slab_sizing == "Pro-Builder Offset (-1/2\" all around)" else W
        pad_l = L - 1.0 if slab_sizing == "Pro-Builder Offset (-1/2\" all around)" else L
        
        if apron_depth_in > 0:
            # 1. Main Shed Pedestal Slab
            elements.append({
                "name": "Concrete Pad (Shed Base)", 
                "cat": "Floor Plate", 
                "x": W/2, 
                "y": pad_l/2.0 + (L - pad_l)/2.0, # Center it on the shed footprint
                "z": -float(slab_thickness)/2.0, 
                "dx": pad_w, 
                "dy": pad_l, 
                "dz": float(slab_thickness), 
                "color": "lightgrey", 
                "size": "Concrete"
            })
            # 2. Step-down Apron (Porch)
            apron_dz = max(1.0, float(slab_thickness) - 2.0)
            apron_z = -2.0 - apron_dz/2.0
            elements.append({
                "name": "Concrete Pad (Apron Porch)", 
                "cat": "Floor Plate", 
                "x": W/2, 
                "y": -apron_depth_in/2.0, 
                "z": apron_z, 
                "dx": W, 
                "dy": apron_depth_in, 
                "dz": apron_dz, 
                "color": "darkgrey", 
                "size": "Concrete"
            })
        else:
            elements.append({
                "name": "Concrete Pad", 
                "cat": "Floor Plate", 
                "x": W/2, 
                "y": L/2, 
                "z": -float(slab_thickness)/2.0, 
                "dx": pad_w, 
                "dy": pad_l, 
                "dz": float(slab_thickness), 
                "color": "lightgrey", 
                "size": "Concrete"
            })

    # 4. WALL FRAMING (2x4)
    theta_rad = math.atan(pitch / 12.0)
    rise = L * (pitch / 12.0)
    
    h_back = H
    h_front = H + rise if roof_style == "Lean-To" else H
    
    stud_h_back = h_back - 4.5
    stud_h_front = h_front - 4.5
    
    # Sole Plate wood sizes (PT on concrete, standard on wood floor)
    sole_size = "2x4 PT" if foundation_type == "Concrete Slab" else "2x4"
    sole_color = "olive" if foundation_type == "Concrete Slab" else "goldenrod"
    sole_label_suffix = " (PT)" if foundation_type == "Concrete Slab" else ""

    # -- BACK WALL (at y = L - 1.75, length = W - 7.0, runs between side walls)
    back_y = L - 1.75
    elements.append({"name": f"Back Sole Plate{sole_label_suffix}", "cat": "Back Wall", "x": W/2, "y": back_y, "z": 0.75, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": sole_color, "size": sole_size})
    elements.append({"name": "Back Top Plate 1", "cat": "Back Wall", "x": W/2, "y": back_y, "z": h_back - 2.25, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
    elements.append({"name": "Back Top Plate 2", "cat": "Back Wall", "x": W/2, "y": back_y, "z": h_back - 0.75, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
    
    if foundation_type == "Concrete Slab":
        for o in get_bolt_offsets(W - 7.0):
            elements.append({"name": "Anchor Bolt (J-Bolt)", "cat": "Foundation Bolts", "x": 3.5 + o, "y": back_y, "z": 1.25, "dx": 0.5, "dy": 0.5, "dz": 4.0, "color": "silver", "size": "J-Bolt"})

    x_pos = 3.5 + 0.75
    while x_pos < W - 3.5 - 0.75:
        elements.append({"name": "Back Stud", "cat": "Back Wall", "x": x_pos, "y": back_y, "z": 1.5 + stud_h_back/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_back, "color": "gold", "size": "2x4"})
        x_pos += stud_spacing
    elements.append({"name": "Back Stud", "cat": "Back Wall", "x": W - 3.5 - 0.75, "y": back_y, "z": 1.5 + stud_h_back/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_back, "color": "gold", "size": "2x4"})

    # -- FRONT WALL (at y = 1.75, length = W - 7.0, with Door)
    front_y = 1.75
    if door_val:
        ro_w = door_w + 2.0
        ro_h = door_h + 2.0
        d_left = door_off - ro_w / 2.0
        d_right = door_off + ro_w / 2.0
        
        if d_left > 3.5:
            elements.append({"name": f"Front Sole Plate (L){sole_label_suffix}", "cat": "Front Wall", "x": (3.5 + d_left)/2, "y": front_y, "z": 0.75, "dx": d_left - 3.5, "dy": 3.5, "dz": 1.5, "color": sole_color, "size": sole_size})
            if foundation_type == "Concrete Slab":
                for o in get_bolt_offsets(d_left - 3.5):
                    elements.append({"name": "Anchor Bolt (J-Bolt)", "cat": "Foundation Bolts", "x": 3.5 + o, "y": front_y, "z": 1.25, "dx": 0.5, "dy": 0.5, "dz": 4.0, "color": "silver", "size": "J-Bolt"})
        if d_right < W - 3.5:
            elements.append({"name": f"Front Sole Plate (R){sole_label_suffix}", "cat": "Front Wall", "x": (d_right + W - 3.5)/2, "y": front_y, "z": 0.75, "dx": W - 3.5 - d_right, "dy": 3.5, "dz": 1.5, "color": sole_color, "size": sole_size})
            if foundation_type == "Concrete Slab":
                for o in get_bolt_offsets(W - 3.5 - d_right):
                    elements.append({"name": "Anchor Bolt (J-Bolt)", "cat": "Foundation Bolts", "x": d_right + o, "y": front_y, "z": 1.25, "dx": 0.5, "dy": 0.5, "dz": 4.0, "color": "silver", "size": "J-Bolt"})
            
        elements.append({"name": "Front Top Plate 1", "cat": "Front Wall", "x": W/2, "y": front_y, "z": h_front - 2.25, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
        elements.append({"name": "Front Top Plate 2", "cat": "Front Wall", "x": W/2, "y": front_y, "z": h_front - 0.75, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
        
        elements.append({"name": "Door King Stud (L)", "cat": "Front Wall", "x": d_left - 2.25, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "darkorange", "size": "2x4"})
        elements.append({"name": "Door King Stud (R)", "cat": "Front Wall", "x": d_right + 2.25, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "darkorange", "size": "2x4"})
        
        elements.append({"name": "Door Jack Stud (L)", "cat": "Front Wall", "x": d_left - 0.75, "y": front_y, "z": 1.5 + ro_h/2, "dx": 1.5, "dy": 3.5, "dz": ro_h, "color": "orange", "size": "2x4"})
        elements.append({"name": "Door Jack Stud (R)", "cat": "Front Wall", "x": d_right + 0.75, "y": front_y, "z": 1.5 + ro_h/2, "dx": 1.5, "dy": 3.5, "dz": ro_h, "color": "orange", "size": "2x4"})
        
        elements.append({"name": "Door Header (Double 2x6)", "cat": "Front Wall", "x": door_off, "y": front_y, "z": 1.5 + ro_h + 2.75, "dx": ro_w + 3.0, "dy": 3.5, "dz": 5.5, "color": "orangered", "size": "2x6"})
        
        crip_h = h_front - 3.0 - (1.5 + ro_h + 5.5)
        if crip_h > 0:
            crip_z = h_front - 3.0 - crip_h/2
            crip_x = d_left + 0.75
            while crip_x < d_right:
                elements.append({"name": "Door Cripple Stud", "cat": "Front Wall", "x": crip_x, "y": front_y, "z": crip_z, "dx": 1.5, "dy": 3.5, "dz": crip_h, "color": "lightsalmon", "size": "2x4"})
                crip_x += stud_spacing
                
        x_pos = 3.5 + 0.75
        while x_pos < W - 3.5 - 0.75:
            if not (d_left - 3.0 < x_pos < d_right + 3.0):
                elements.append({"name": "Front Stud", "cat": "Front Wall", "x": x_pos, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "gold", "size": "2x4"})
            x_pos += stud_spacing
        if not (d_left - 3.0 < (W - 3.5 - 0.75) < d_right + 3.0):
            elements.append({"name": "Front Stud", "cat": "Front Wall", "x": W - 3.5 - 0.75, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "gold", "size": "2x4"})
    else:
        elements.append({"name": f"Front Sole Plate{sole_label_suffix}", "cat": "Front Wall", "x": W/2, "y": front_y, "z": 0.75, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": sole_color, "size": sole_size})
        elements.append({"name": "Front Top Plate 1", "cat": "Front Wall", "x": W/2, "y": front_y, "z": h_front - 2.25, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
        elements.append({"name": "Front Top Plate 2", "cat": "Front Wall", "x": W/2, "y": front_y, "z": h_front - 0.75, "dx": W - 7.0, "dy": 3.5, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
        
        if foundation_type == "Concrete Slab":
            for o in get_bolt_offsets(W - 7.0):
                elements.append({"name": "Anchor Bolt (J-Bolt)", "cat": "Foundation Bolts", "x": 3.5 + o, "y": front_y, "z": 1.25, "dx": 0.5, "dy": 0.5, "dz": 4.0, "color": "silver", "size": "J-Bolt"})

        x_pos = 3.5 + 0.75
        while x_pos < W - 3.5 - 0.75:
            elements.append({"name": "Front Stud", "cat": "Front Wall", "x": x_pos, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "gold", "size": "2x4"})
            x_pos += stud_spacing
        elements.append({"name": "Front Stud", "cat": "Front Wall", "x": W - 3.5 - 0.75, "y": front_y, "z": 1.5 + stud_h_front/2, "dx": 1.5, "dy": 3.5, "dz": stud_h_front, "color": "gold", "size": "2x4"})

    # -- LEFT & RIGHT WALLS (Side walls along Y direction)
    for wall_name, wall_x in [("Left Wall", 1.75), ("Right Wall", W - 1.75)]:
        # Sole Plate
        elements.append({"name": f"{wall_name} Sole Plate{sole_label_suffix}", "cat": wall_name, "x": wall_x, "y": L/2, "z": 0.75, "dx": 3.5, "dy": L, "dz": 1.5, "color": sole_color, "size": sole_size})
        if foundation_type == "Concrete Slab":
            for o in get_bolt_offsets(L):
                elements.append({"name": "Anchor Bolt (J-Bolt)", "cat": "Foundation Bolts", "x": wall_x, "y": o, "z": 1.25, "dx": 0.5, "dy": 0.5, "dz": 4.0, "color": "silver", "size": "J-Bolt"})
        
        # Sloped Top Plates for Lean-To vs. Flat for Gable
        if roof_style == "Lean-To":
            l_slope = L / math.cos(theta_rad)
            z_mid_plate = H + rise / 2.0
            elements.append({"name": f"{wall_name} Top Plate 1", "cat": wall_name, "x": wall_x, "y": L/2, "z": z_mid_plate - 2.25, "dx": 3.5, "dy": l_slope, "dz": 1.5, "rx": -theta_rad, "ry": 0.0, "rz": 0.0, "color": "goldenrod", "size": "2x4"})
            elements.append({"name": f"{wall_name} Top Plate 2", "cat": wall_name, "x": wall_x, "y": L/2, "z": z_mid_plate - 0.75, "dx": 3.5, "dy": l_slope, "dz": 1.5, "rx": -theta_rad, "ry": 0.0, "rz": 0.0, "color": "goldenrod", "size": "2x4"})
        else:
            elements.append({"name": f"{wall_name} Top Plate 1", "cat": wall_name, "x": wall_x, "y": L/2, "z": H - 2.25, "dx": 3.5, "dy": L, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
            elements.append({"name": f"{wall_name} Top Plate 2", "cat": wall_name, "x": wall_x, "y": L/2, "z": H - 0.75, "dx": 3.5, "dy": L, "dz": 1.5, "color": "goldenrod", "size": "2x4"})
            
        # Left wall with potential window
        if wall_name == "Left Wall" and win_val:
            w_ro_w = win_w + 2.0
            w_ro_h = win_h + 2.0
            w_left = win_off - w_ro_w / 2.0
            w_right = win_off + w_ro_w / 2.0
            z_bottom = win_sill
            z_top = z_bottom + w_ro_h
            
            # King Studs
            h_lk = H + rise - (w_left - 2.25) * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
            h_rk = H + rise - (w_right + 2.25) * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
            
            elements.append({"name": "Window King Stud (L)", "cat": wall_name, "x": wall_x, "y": w_left - 2.25, "z": 1.5 + h_lk/2, "dx": 3.5, "dy": 1.5, "dz": h_lk, "color": "darkorange", "size": "2x4"})
            elements.append({"name": "Window King Stud (R)", "cat": wall_name, "x": wall_x, "y": w_right + 2.25, "z": 1.5 + h_rk/2, "dx": 3.5, "dy": 1.5, "dz": h_rk, "color": "darkorange", "size": "2x4"})
            
            # Jack Studs
            jack_h = z_top - 1.5
            elements.append({"name": "Window Jack Stud (L)", "cat": wall_name, "x": wall_x, "y": w_left - 0.75, "z": 1.5 + jack_h/2, "dx": 3.5, "dy": 1.5, "dz": jack_h, "color": "orange", "size": "2x4"})
            elements.append({"name": "Window Jack Stud (R)", "cat": wall_name, "x": wall_x, "y": w_right + 0.75, "z": 1.5 + jack_h/2, "dx": 3.5, "dy": 1.5, "dz": jack_h, "color": "orange", "size": "2x4"})
            
            # Sill & Header
            elements.append({"name": "Window Sill Plate", "cat": wall_name, "x": wall_x, "y": win_off, "z": z_bottom - 0.75, "dx": 3.5, "dy": w_ro_w, "dz": 1.5, "color": "orangered", "size": "2x4"})
            elements.append({"name": "Window Header (Double 2x6)", "cat": wall_name, "x": wall_x, "y": win_off, "z": z_top + 2.75, "dx": 3.5, "dy": w_ro_w + 3.0, "dz": 5.5, "color": "orangered", "size": "2x6"})
            
            # Cripples Below
            crip_below_h = z_bottom - 3.0
            if crip_below_h > 0:
                crip_y = w_left + 0.75
                while crip_y < w_right:
                    elements.append({"name": "Window Cripple (Below)", "cat": wall_name, "x": wall_x, "y": crip_y, "z": 1.5 + crip_below_h/2, "dx": 3.5, "dy": 1.5, "dz": crip_below_h, "color": "lightsalmon", "size": "2x4"})
                    crip_y += stud_spacing
                    
            # Cripples Above
            crip_y = w_left + 0.75
            while crip_y < w_right:
                h_crip_limit = H + rise - crip_y * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
                crip_above_h = h_crip_limit - (z_top + 5.5 - 1.5)
                if crip_above_h > 0:
                    elements.append({"name": "Window Cripple (Above)", "cat": wall_name, "x": wall_x, "y": crip_y, "z": (z_top + 5.5) + crip_above_h/2, "dx": 3.5, "dy": 1.5, "dz": crip_above_h, "color": "lightsalmon", "size": "2x4"})
                crip_y += stud_spacing
                
            # Regular studs
            y_pos = 0.75
            while y_pos < L - 0.75:
                if not (w_left - 3.0 < y_pos < w_right + 3.0):
                    h_stud_y = H + rise - y_pos * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
                    elements.append({"name": f"{wall_name} Stud", "cat": wall_name, "x": wall_x, "y": y_pos, "z": 1.5 + h_stud_y/2, "dx": 3.5, "dy": 1.5, "dz": h_stud_y, "color": "gold", "size": "2x4"})
                y_pos += stud_spacing
            if not (w_left - 3.0 < (L - 0.75) < w_right + 3.0):
                h_stud_y = H + rise - (L - 0.75) * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
                elements.append({"name": f"{wall_name} Stud", "cat": wall_name, "x": wall_x, "y": L - 0.75, "z": 1.5 + h_stud_y/2, "dx": 3.5, "dy": 1.5, "dz": h_stud_y, "color": "gold", "size": "2x4"})
        else:
            # Right wall or left wall without window
            y_pos = 0.75
            while y_pos < L - 0.75:
                h_stud_y = H + rise - y_pos * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
                elements.append({"name": f"{wall_name} Stud", "cat": wall_name, "x": wall_x, "y": y_pos, "z": 1.5 + h_stud_y/2, "dx": 3.5, "dy": 1.5, "dz": h_stud_y, "color": "gold", "size": "2x4"})
                y_pos += stud_spacing
            h_stud_y = H + rise - (L - 0.75) * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
            elements.append({"name": f"{wall_name} Stud", "cat": wall_name, "x": wall_x, "y": L - 0.75, "z": 1.5 + h_stud_y/2, "dx": 3.5, "dy": 1.5, "dz": h_stud_y, "color": "gold", "size": "2x4"})

        # Corner backers (height matched)
        h_front_b = H + rise - 2.25 * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
        h_back_b = H + rise - (L - 2.25) * (rise / L) - 4.5 if roof_style == "Lean-To" else stud_h_back
        elements.append({"name": "Corner Backer Stud", "cat": wall_name, "x": wall_x, "y": 2.25, "z": 1.5+h_front_b/2, "dx": 3.5, "dy": 1.5, "dz": h_front_b, "color": "khaki", "size": "2x4"})
        elements.append({"name": "Corner Backer Stud", "cat": wall_name, "x": wall_x, "y": L - 2.25, "z": 1.5+h_back_b/2, "dx": 3.5, "dy": 1.5, "dz": h_back_b, "color": "khaki", "size": "2x4"})

    # 5. ROOF GEOMETRY
    if roof_style == "Lean-To":
        raft_slope_len = (L + front_overhang_in + overhang) / math.cos(theta_rad)
        y_c = L/2.0 + (overhang - front_overhang_in)/2.0
        z_mid_roof = H + rise - y_c * (rise / L) + 1.5
        
        raft_x = 0.75
        while raft_x < W - 0.75:
            elements.append({
                "name": "Rafter (Lean-To)", "cat": "Roof",
                "x": raft_x, "y": y_c, "z": z_mid_roof,
                "dx": 1.5, "dy": raft_slope_len, "dz": 3.5,
                "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
                "color": "crimson", "size": "2x4"
            })
            raft_x += rafter_spacing
        elements.append({
            "name": "Rafter (Lean-To)", "cat": "Roof",
            "x": W - 0.75, "y": y_c, "z": z_mid_roof,
            "dx": 1.5, "dy": raft_slope_len, "dz": 3.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "crimson", "size": "2x4"
        })
    else:
        run = W / 2.0
        peak_z = H + run * (pitch / 12.0)
        
        elements.append({"name": "Ridge Board (2x6)", "cat": "Roof", "x": W/2, "y": L/2, "z": peak_z - 2.75, "dx": 1.5, "dy": L, "dz": 5.5, "color": "indianred", "size": "2x6"})
        
        raft_run = run - 0.75
        raft_slope_len = raft_run / math.cos(theta_rad)
        total_raft_len = raft_slope_len + overhang / math.cos(theta_rad)
        overhang_slope_len = overhang / math.cos(theta_rad)
        
        raft_y = 0.75
        while raft_y < L - 0.75:
            x_cnt_l = (W/2 - 0.75) - (total_raft_len / 2) * math.cos(theta_rad)
            z_cnt_l = (peak_z - 1.75) - (total_raft_len / 2) * math.sin(theta_rad)
            elements.append({
                "name": "Left Rafter", "cat": "Roof",
                "x": x_cnt_l, "y": raft_y, "z": z_cnt_l,
                "dx": total_raft_len, "dy": 1.5, "dz": 3.5,
                "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
                "color": "crimson", "size": "2x4"
            })
            
            x_cnt_r = (W/2 + 0.75) + (total_raft_len / 2) * math.cos(theta_rad)
            z_cnt_r = (peak_z - 1.75) - (total_raft_len / 2) * math.sin(theta_rad)
            elements.append({
                "name": "Right Rafter", "cat": "Roof",
                "x": x_cnt_r, "y": raft_y, "z": z_cnt_r,
                "dx": total_raft_len, "dy": 1.5, "dz": 3.5,
                "rx": 0.0, "ry": theta_rad, "rz": 0.0,
                "color": "crimson", "size": "2x4"
            })
            raft_y += rafter_spacing
            
        x_cnt_l = (W/2 - 0.75) - (total_raft_len / 2) * math.cos(theta_rad)
        z_cnt_l = (peak_z - 1.75) - (total_raft_len / 2) * math.sin(theta_rad)
        elements.append({
            "name": "Left Rafter", "cat": "Roof",
            "x": x_cnt_l, "y": L - 0.75, "z": z_cnt_l,
            "dx": total_raft_len, "dy": 1.5, "dz": 3.5,
            "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
            "color": "crimson", "size": "2x4"
        })
        x_cnt_r = (W/2 + 0.75) + (total_raft_len / 2) * math.cos(theta_rad)
        z_cnt_r = (peak_z - 1.75) - (total_raft_len / 2) * math.sin(theta_rad)
        elements.append({
            "name": "Right Rafter", "cat": "Roof",
            "x": x_cnt_r, "y": L - 0.75, "z": z_cnt_r,
            "dx": total_raft_len, "dy": 1.5, "dz": 3.5,
            "rx": 0.0, "ry": theta_rad, "rz": 0.0,
            "color": "crimson", "size": "2x4"
        })

    # 6. FINISHED MODE SIDING & PANELING (Skinned panels, door/window visual models)
    # -- Roof Shingles --
    if roof_style == "Gable":
        # Two sloped panels on top of rafters, meeting exactly at peak (W/2)
        shingle_slope_len = (W/2 + overhang) / math.cos(theta_rad)
        left_shingle_x = W/2 - (shingle_slope_len / 2) * math.cos(theta_rad)
        left_shingle_z = peak_z - (shingle_slope_len / 2) * math.sin(theta_rad) + 0.1
        y_c = L/2.0 + (overhang - front_overhang_in)/2.0
        elements.append({
            "name": "Left Roof Shingles", "cat": "Roof Shingles",
            "x": left_shingle_x, "y": y_c, "z": left_shingle_z,
            "dx": shingle_slope_len, "dy": L + front_overhang_in + overhang, "dz": 0.5,
            "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
            "color": "darkslategrey", "size": "Shingles"
        })
        
        right_shingle_x = W/2 + (shingle_slope_len / 2) * math.cos(theta_rad)
        right_shingle_z = peak_z - (shingle_slope_len / 2) * math.sin(theta_rad) + 0.1
        elements.append({
            "name": "Right Roof Shingles", "cat": "Roof Shingles",
            "x": right_shingle_x, "y": y_c, "z": right_shingle_z,
            "dx": shingle_slope_len, "dy": L + front_overhang_in + overhang, "dz": 0.5,
            "rx": 0.0, "ry": theta_rad, "rz": 0.0,
            "color": "darkslategrey", "size": "Shingles"
        })
    else:
        # Lean-To roof: single sloped panel on top of rafters
        raft_slope_len = (L + front_overhang_in + overhang) / math.cos(theta_rad)
        y_c = L/2.0 + (overhang - front_overhang_in)/2.0
        z_mid_roof = H + rise - y_c * (rise / L) + 1.5 + 1.85
        elements.append({
            "name": "Roof Shingles (Lean-To)", "cat": "Roof Shingles",
            "x": W/2, "y": y_c, "z": z_mid_roof,
            "dx": W + 24.0, "dy": raft_slope_len, "dz": 0.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "darkslategrey", "size": "Shingles"
        })

    # -- Fascia & Rake Trim Boards --
    if roof_style == "Gable":
        # Left side eave fascia (overlaps rakes front & back by extending dy by 1.5")
        # Center of Left Fascia is calculated to line up flush with rake board ends under rotation
        left_fascia_x = W/2 - (total_raft_len + 0.375) * math.cos(theta_rad) + 2.5 * math.sin(theta_rad)
        left_fascia_z = peak_z + 0.1 - (total_raft_len + 0.375) * math.sin(theta_rad) - 2.5 * math.cos(theta_rad)
        elements.append({
            "name": "Left Fascia Board", "cat": "Fascia Trim",
            "x": left_fascia_x, "y": y_c, "z": left_fascia_z,
            "dx": 0.75, "dy": L + front_overhang_in + overhang + 1.5, "dz": 5.5,
            "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        # Right side eave fascia (overlaps rakes front & back by extending dy by 1.5")
        right_fascia_x = W/2 + (total_raft_len + 0.375) * math.cos(theta_rad) - 2.5 * math.sin(theta_rad)
        elements.append({
            "name": "Right Fascia Board", "cat": "Fascia Trim",
            "x": right_fascia_x, "y": y_c, "z": left_fascia_z,
            "dx": 0.75, "dy": L + front_overhang_in + overhang + 1.5, "dz": 5.5,
            "rx": 0.0, "ry": theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        
        # Gable Rake Boards (Front & Back sloped trim, ends meet eave fascia inner faces)
        # Left Rake Board center:
        left_rake_x = W/2 - (total_raft_len / 2) * math.cos(theta_rad) + 2.5 * math.sin(theta_rad)
        left_rake_z = peak_z + 0.1 - (total_raft_len / 2) * math.sin(theta_rad) - 2.5 * math.cos(theta_rad)
        # Right Rake Board center:
        right_rake_x = W/2 + (total_raft_len / 2) * math.cos(theta_rad) - 2.5 * math.sin(theta_rad)
        right_rake_z = peak_z + 0.1 - (total_raft_len / 2) * math.sin(theta_rad) - 2.5 * math.cos(theta_rad)

        # Front rake sloped trim (Left)
        elements.append({
            "name": "Front Left Rake Board", "cat": "Fascia Trim",
            "x": left_rake_x, "y": -front_overhang_in - 0.375, "z": left_rake_z,
            "dx": total_raft_len, "dy": 0.75, "dz": 5.5,
            "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        # Front rake sloped trim (Right)
        elements.append({
            "name": "Front Right Rake Board", "cat": "Fascia Trim",
            "x": right_rake_x, "y": -front_overhang_in - 0.375, "z": right_rake_z,
            "dx": total_raft_len, "dy": 0.75, "dz": 5.5,
            "rx": 0.0, "ry": theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        # Back rake sloped trim (Left)
        elements.append({
            "name": "Back Left Rake Board", "cat": "Fascia Trim",
            "x": left_rake_x, "y": L + overhang + 0.375, "z": left_rake_z,
            "dx": total_raft_len, "dy": 0.75, "dz": 5.5,
            "rx": 0.0, "ry": -theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        # Back rake sloped trim (Right)
        elements.append({
            "name": "Back Right Rake Board", "cat": "Fascia Trim",
            "x": right_rake_x, "y": L + overhang + 0.375, "z": right_rake_z,
            "dx": total_raft_len, "dy": 0.75, "dz": 5.5,
            "rx": 0.0, "ry": theta_rad, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
    else:
        # Lean-To: Front (High) and Back (Low) Fascia Boards
        # Front (High side) fascia (extends left & right to overlap side rakes, dx = W + 25.5)
        # Center is at v_center = -raft_slope_len/2 - 0.375
        y_front_f = -front_overhang_in - 0.375 * math.cos(theta_rad) - 2.5 * math.sin(theta_rad)
        z_front_f = z_mid_roof + (raft_slope_len / 2 + 0.375) * math.sin(theta_rad) - 2.5 * math.cos(theta_rad)
        elements.append({
            "name": "Front Fascia Board", "cat": "Fascia Trim",
            "x": W/2, "y": y_front_f, "z": z_front_f,
            "dx": W + 25.5, "dy": 0.75, "dz": 5.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        # Back (Low side) fascia (extends left & right to overlap side rakes, dx = W + 25.5)
        # Center is at v_center = raft_slope_len/2 + 0.375
        y_back_f = L + overhang + 0.375 * math.cos(theta_rad) - 2.5 * math.sin(theta_rad)
        z_back_f = z_mid_roof - (raft_slope_len / 2 + 0.375) * math.sin(theta_rad) - 2.5 * math.cos(theta_rad)
        elements.append({
            "name": "Back Fascia Board", "cat": "Fascia Trim",
            "x": W/2, "y": y_back_f, "z": z_back_f,
            "dx": W + 25.5, "dy": 0.75, "dz": 5.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        
        # Left and Right sloped Side Rake Boards (fit flush between front/back fascia)
        # They run along the slope, centered at y_rake
        y_rake = y_c - 2.5 * math.sin(theta_rad)
        z_rake = z_mid_roof - 2.5 * math.cos(theta_rad)
        elements.append({
            "name": "Left Rake Board", "cat": "Fascia Trim",
            "x": -12.0 - 0.375, "y": y_rake, "z": z_rake,
            "dx": 0.75, "dy": raft_slope_len, "dz": 5.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })
        elements.append({
            "name": "Right Rake Board", "cat": "Fascia Trim",
            "x": W + 12.0 + 0.375, "y": y_rake, "z": z_rake,
            "dx": 0.75, "dy": raft_slope_len, "dz": 5.5,
            "rx": -theta_rad, "ry": 0.0, "rz": 0.0,
            "color": "khaki", "size": "Fascia"
        })

    # -- Siding: 48\"×96\" modules from siding_layout (flush quads + wireframe seams) --
    elements.extend(build_siding_panels(config))

    # -- Door and Window Visual Models --
    if door_val:
        # Door casing trim (1x4 trim around the door opening)
        # Left trim
        elements.append({
            "name": "Door Casing Left", "cat": "Door Panel",
            "x": door_off - door_w/2.0 - 1.75, "y": 0.25 + 0.75 + 0.1, "z": door_h/2.0 + 1.5,
            "dx": 3.5, "dy": 0.75, "dz": door_h + 3.0,
            "color": "khaki", "size": "Door Trim"
        })
        # Right trim
        elements.append({
            "name": "Door Casing Right", "cat": "Door Panel",
            "x": door_off + door_w/2.0 + 1.75, "y": 0.25 + 0.75 + 0.1, "z": door_h/2.0 + 1.5,
            "dx": 3.5, "dy": 0.75, "dz": door_h + 3.0,
            "color": "khaki", "size": "Door Trim"
        })
        # Top trim
        elements.append({
            "name": "Door Casing Top", "cat": "Door Panel",
            "x": door_off, "y": 0.25 + 0.75 + 0.1, "z": door_h + 1.5 + 1.75,
            "dx": door_w + 7.0, "dy": 0.75, "dz": 3.5,
            "color": "khaki", "size": "Door Trim"
        })

        if door_w >= 48.0:
            # Double doors
            # Left Door Panel
            elements.append({
                "name": "Door Panel Left", "cat": "Door Panel",
                "x": door_off - door_w/4.0 - 0.125, "y": 0.25 + 0.75, "z": door_h/2.0 + 1.5,
                "dx": door_w/2.0 - 0.25, "dy": 1.5, "dz": door_h,
                "color": "sienna", "size": "Door"
            })
            # Right Door Panel
            elements.append({
                "name": "Door Panel Right", "cat": "Door Panel",
                "x": door_off + door_w/4.0 + 0.125, "y": 0.25 + 0.75, "z": door_h/2.0 + 1.5,
                "dx": door_w/2.0 - 0.25, "dy": 1.5, "dz": door_h,
                "color": "sienna", "size": "Door"
            })
            # Black T-Handle Hardware
            # Escutcheon backplate
            elements.append({
                "name": "Door Handle Plate", "cat": "Door Panel",
                "x": door_off + 2.0, "y": 0.25 + 0.75 + 1.5 + 0.1, "z": 42.0,
                "dx": 1.5, "dy": 0.2, "dz": 2.5,
                "color": "black", "size": "Hardware"
            })
            # Handle grip
            elements.append({
                "name": "Door Handle", "cat": "Door Panel",
                "x": door_off + 2.0, "y": 0.25 + 0.75 + 1.5 + 0.6, "z": 42.0,
                "dx": 3.5, "dy": 0.8, "dz": 0.8,
                "color": "black", "size": "Hardware"
            })
        else:
            # Single door
            elements.append({
                "name": "Door Panel", "cat": "Door Panel",
                "x": door_off, "y": 0.25 + 0.75, "z": door_h/2.0 + 1.5,
                "dx": door_w, "dy": 1.5, "dz": door_h,
                "color": "sienna", "size": "Door"
            })
            # Black Door Knob Hardware
            elements.append({
                "name": "Door Knob", "cat": "Door Panel",
                "x": door_off + door_w/2.0 - 3.0, "y": 0.25 + 0.75 + 1.5 + 0.5, "z": 42.0,
                "dx": 2.0, "dy": 1.0, "dz": 2.0,
                "color": "black", "size": "Hardware"
            })
    if win_val:
        left_side_x = 0.25
        # Glass window pane
        elements.append({
            "name": "Window Glass Pane", "cat": "Window Panel",
            "x": left_side_x + 0.25, "y": win_off, "z": win_sill + win_h/2.0,
            "dx": 0.1, "dy": win_w - 2.0, "dz": win_h - 2.0,
            "color": "skyblue", "size": "Glass"
        })
        # White window frame border
        elements.append({
            "name": "Window Frame", "cat": "Window Panel",
            "x": left_side_x + 0.25, "y": win_off, "z": win_sill + win_h/2.0,
            "dx": 0.4, "dy": win_w, "dz": win_h,
            "color": "khaki", "size": "Window Frame"
        })

    if show_furniture:
        _append_furniture_elements(elements, W, L, get_floor_z(foundation_type))

    # -- Soffit panels (enclosed eaves) --
    if enclosed_eaves:
        soffit_color = "#E8E4DF"
        soffit_strip_w = 12.0  # typical 12" vented soffit strips
        side_overhang_in = 12.0
        underside_drop = 1.75 * math.cos(theta_rad) + 0.5  # rafter half-depth + sheathing

        def _lerp_pt(a: list, b: list, t: float) -> list:
            return [a[i] + t * (b[i] - a[i]) for i in range(3)]

        def _edge_len(p1: list, p2: list) -> float:
            return math.sqrt(sum((p2[i] - p1[i]) ** 2 for i in range(3)))

        def _subdivide_soffit_quad(
            p1: list, p2: list, p3: list, p4: list,
        ) -> list[tuple[list, list, list, list]]:
            """Split a soffit quad into narrow strips along the p1→p2 edge."""
            span = _edge_len(p1, p2)
            n = max(1, math.ceil(span / soffit_strip_w))
            strips: list[tuple[list, list, list, list]] = []
            for i in range(n):
                t0, t1 = i / n, (i + 1) / n
                strips.append((
                    _lerp_pt(p1, p2, t0),
                    _lerp_pt(p1, p2, t1),
                    _lerp_pt(p4, p3, t1),
                    _lerp_pt(p4, p3, t0),
                ))
            return strips

        def _append_soffit_strips(name: str, p1, p2, p3, p4) -> None:
            for idx, (sp1, sp2, sp3, sp4) in enumerate(
                _subdivide_soffit_quad(p1, p2, p3, p4), start=1
            ):
                elements.append({
                    "name": f"{name} Strip {idx}",
                    "cat": "Soffit",
                    "type": "quad",
                    "p1": sp1,
                    "p2": sp2,
                    "p3": sp3,
                    "p4": sp4,
                    "color": soffit_color,
                    "size": "Soffit Panel",
                })

        def leanto_underside_z(y: float) -> float:
            return H + rise - y * (rise / L) + 1.5 - underside_drop

        if roof_style == "Lean-To":
            x_left = -side_overhang_in
            x_right = W + side_overhang_in
            y_rake_start = -front_overhang_in
            y_rake_end = L + overhang

            # Front eave: strips along width (p1→p2)
            _append_soffit_strips(
                "Front Soffit",
                [x_left, 0.0, leanto_underside_z(0.0)],
                [x_right, 0.0, leanto_underside_z(0.0)],
                [x_right, -front_overhang_in, leanto_underside_z(-front_overhang_in)],
                [x_left, -front_overhang_in, leanto_underside_z(-front_overhang_in)],
            )
            # Back eave: strips along width
            _append_soffit_strips(
                "Back Soffit",
                [x_left, L, leanto_underside_z(L)],
                [x_right, L, leanto_underside_z(L)],
                [x_right, L + overhang, leanto_underside_z(L + overhang)],
                [x_left, L + overhang, leanto_underside_z(L + overhang)],
            )
            # Side rake soffits: strips along slope length (p1→p4)
            _append_soffit_strips(
                "Left Soffit",
                [0.0, y_rake_start, leanto_underside_z(y_rake_start)],
                [0.0, y_rake_end, leanto_underside_z(y_rake_end)],
                [-side_overhang_in, y_rake_end, leanto_underside_z(y_rake_end)],
                [-side_overhang_in, y_rake_start, leanto_underside_z(y_rake_start)],
            )
            _append_soffit_strips(
                "Right Soffit",
                [W, y_rake_start, leanto_underside_z(y_rake_start)],
                [W, y_rake_end, leanto_underside_z(y_rake_end)],
                [W + side_overhang_in, y_rake_end, leanto_underside_z(y_rake_end)],
                [W + side_overhang_in, y_rake_start, leanto_underside_z(y_rake_start)],
            )
        else:
            run = W / 2.0
            peak_z = H + run * (pitch / 12.0)

            def gable_underside_z(x: float) -> float:
                return peak_z - abs(x - W / 2.0) * (pitch / 12.0) + 1.5 - underside_drop

            y_start = -front_overhang_in
            y_end = L + overhang
            for side, x_wall, x_fascia in [
                ("Left", 0.0, -overhang),
                ("Right", W, W + overhang),
            ]:
                _append_soffit_strips(
                    f"{side} Eave Soffit",
                    [x_fascia, y_start, gable_underside_z(x_fascia)],
                    [x_wall, y_start, gable_underside_z(x_wall)],
                    [x_wall, y_end, gable_underside_z(x_wall)],
                    [x_fascia, y_end, gable_underside_z(x_fascia)],
                )


    return elements
