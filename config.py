"""Shed configuration dataclasses and validation helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PriceConfig:
    """Unit prices for BOM calculations."""

    price_2x4_8: float = 3.98
    price_2x4_12: float = 6.25
    price_2x4_16: float = 8.50
    price_2x4_8_pt: float = 5.98
    price_2x4_12_pt: float = 8.50
    price_2x4_16_pt: float = 11.25
    price_2x6_8: float = 5.98
    price_2x6_12: float = 9.50
    price_2x6_16: float = 12.75
    price_4x4_12: float = 18.50
    price_plywood: float = 17.50
    price_jbolt: float = 3.50
    price_door: float = 150.00
    price_window: float = 85.00
    price_t1_11: float = 34.50
    price_osb_3_4: float = 24.50
    price_shingles: float = 36.00
    price_felt: float = 28.00
    price_drip_edge: float = 8.50
    price_ridge_cap: float = 42.00
    price_framing_nails: float = 22.50
    price_siding_nails: float = 18.50
    price_roofing_nails: float = 14.00
    price_paint: float = 45.00
    price_housewrap: float = 24.00
    price_1x4_10: float = 12.50
    price_1x6_12: float = 16.50
    price_ridge_vent: float = 14.00
    price_starter_shingles: float = 38.00
    price_ready_mix_yard: float = 170.00
    price_concrete_delivery: float = 150.00
    price_gravel_ton: float = 45.00
    price_fiber_per_cu_yd: float = 10.00
    include_fiber_in_concrete: bool = True
    price_vapor_barrier: float = 40.00
    price_slab_excavation: float = 500.00
    price_slab_finishing_sqft: float = 6.00
    price_wall_insulation: float = 35.00
    price_roof_insulation: float = 45.00
    price_drywall_sheet: float = 15.00
    price_shiplap_sqft: float = 2.50
    price_sanded_plywood: float = 35.00
    price_drywall_supplies: float = 30.00
    price_electrical_inspection: float = 275.00
    price_electrical_permit: float = 200.00
    price_subpanel_60a: float = 100.00
    price_subpanel_100a: float = 150.00
    price_breakers_assorted: float = 45.00
    price_feeder_6_3_per_ft: float = 2.50
    price_wire_12_2_per_ft: float = 0.65
    price_conduit_1inch_per_ft: float = 1.25
    price_outlets_switches_lights: float = 120.00
    price_ground_rod_kit: float = 28.00
    price_licensed_electrician_labor: float = 1500.00
    include_electrician_labor: bool = False
    price_lumber_delivery: float = 99.00
    price_dumpster_disposal: float = 200.00
    price_diy_tools: float = 150.00
    price_soffit_sqft: float = 1.25
    price_plate_compactor_rental: float = 75.00
    price_pump_truck_fee: float = 350.00
    include_gutters: bool = True
    include_diy_labor: bool = False
    include_pump_truck: bool = False
    include_plate_compactor: bool = True
    include_foundation: bool = True
    include_framing: bool = True
    include_envelope: bool = True
    include_openings: bool = True
    include_finishes: bool = True
    include_logistics: bool = True
    include_electrical: bool = True
    include_foundation_full: bool = False


SIDING_COLOR_MAP = {
    "Slate Grey": "#3A4B5C",
    "Charcoal Black": "#2C3E50",
    "Classic Barn Red": "#8B2626",
    "Sage Green": "#6E7D6A",
    "Warm Sand": "#D2B48C",
    "White / Cream": "#F4F6F6",
    "Natural Pine": "#D5A980",
}
SHINGLE_COLOR_MAP = {
    "Charcoal Black": "#22252A",
    "Slate Grey": "#5E6F74",
    "Weathered Wood Brown": "#5A4D41",
    "Forest Green": "#2E4F3B",
}
TRIM_COLOR_MAP = {
    "Bright White": "#FCFDFD",
    "Midnight Black": "#1C1D1F",
    "Natural Redwood": "#A0522D",
}


@dataclass
class ShedConfig:
    """All shed dimensions, options, and styling."""

    width_ft: int = 16
    length_ft: int = 12
    height_ft: int = 8
    roof_style: str = "Lean-To"
    pitch: int = 4
    foundation_type: str = "Concrete Slab"
    slab_sizing: str = "Exact"
    slab_thickness: int = 6
    apron_depth_ft: int = 4
    stud_spacing_in: int = 16
    rafter_spacing_in: int = 24
    overhang_in: int = 12
    front_overhang_in: int = 24
    door_width: int = 60
    door_height: int = 72
    door_offset: int = 60
    window_width: int = 24
    window_height: int = 24
    window_sill_height: int = 36
    window_offset: int = 48
    visual_mode: str = "Framing Mode"
    show_furniture: bool = True
    interior_finish: str = "None"
    include_electrical: bool = False
    electrical_service_amps: int = 60
    feeder_distance_ft: int = 65
    buried_conduit: bool = True
    enclosed_eaves: bool = False
    siding_color_opt: str = "Slate Grey"
    shingle_color_opt: str = "Charcoal Black"
    trim_color_opt: str = "Bright White"
    foundation_spec_no_haul: bool = False
    foundation_spec_no_haul_note: str = ""
    foundation_spec_truck_access: bool = True
    foundation_spec_owner_setback: bool = True
    prices: PriceConfig = field(default_factory=PriceConfig)

    @property
    def W(self) -> float:
        return self.width_ft * 12.0

    @property
    def L(self) -> float:
        return self.length_ft * 12.0

    @property
    def H(self) -> float:
        return self.height_ft * 12.0

    @property
    def Rise(self) -> float:
        return self.L * (self.pitch / 12.0)

    @property
    def theta(self) -> float:
        return math.atan(self.pitch / 12.0)

    @property
    def footprint_sq_ft(self) -> float:
        return float(self.width_ft * self.length_ft)

    @property
    def siding_hex(self) -> str:
        return SIDING_COLOR_MAP[self.siding_color_opt]

    @property
    def shingle_hex(self) -> str:
        return SHINGLE_COLOR_MAP[self.shingle_color_opt]

    @property
    def trim_hex(self) -> str:
        if self.trim_color_opt == "Match Siding":
            return self.siding_hex
        return TRIM_COLOR_MAP[self.trim_color_opt]

    @property
    def apron_depth_in(self) -> float:
        return self.apron_depth_ft * 12.0

    def door_validation(self) -> tuple[bool, Optional[str]]:
        ro_w = self.door_width + 2.0
        door_left = self.door_offset - ro_w / 2.0
        door_right = self.door_offset + ro_w / 2.0
        front_plate_under = self.H - 3.0
        if self.roof_style == "Lean-To":
            front_plate_under = self.H + self.Rise - 3.0
        door_header_top = self.door_height + 2.0 + 5.5
        if door_left < 3.5 or door_right > self.W - 3.5:
            return False, "Door position/width exceeds the front wall dimensions."
        if door_header_top > front_plate_under:
            return False, "Door height collides with the top plate."
        return True, None

    def window_validation(self) -> tuple[bool, Optional[str]]:
        ro_w = self.window_width + 2.0
        window_left = self.window_offset - ro_w / 2.0
        window_right = self.window_offset + ro_w / 2.0
        plate_under_right = self.H - 3.0
        if self.roof_style == "Lean-To":
            plate_under_right = (
                self.H + self.Rise - window_right * (self.Rise / self.L) - 3.0
            )
        window_header_top = self.window_sill_height + self.window_height + 2.0 + 5.5
        if window_left < 0.0 or window_right > self.L:
            return False, "Window position/width exceeds the side wall dimensions."
        if window_header_top > plate_under_right:
            return False, "Window height collides with the top plate or header."
        return True, None

    @property
    def door_valid(self) -> bool:
        return self.door_validation()[0]

    @property
    def window_valid(self) -> bool:
        return self.window_validation()[0]

    def header_span_in(self, opening_width: float) -> float:
        """Rough opening width plus jack/king stud allowance for header."""
        return opening_width + 2.0 + 3.0


def config_from_dict(data: dict) -> ShedConfig:
    """Build ShedConfig from a preset dict (prices merged separately)."""
    prices_data = data.pop("prices", None)
    cfg = ShedConfig(**{k: v for k, v in data.items() if k != "prices"})
    if prices_data:
        cfg.prices = PriceConfig(**prices_data)
    return cfg
