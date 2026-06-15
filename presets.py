"""Named shed configuration presets."""

from __future__ import annotations

from config import PriceConfig, ShedConfig

PRESETS: dict[str, dict] = {
    "Portland 16×12 Lean-To DIY": {
        "width_ft": 16,
        "length_ft": 12,
        "height_ft": 8,
        "roof_style": "Lean-To",
        "pitch": 4,
        "foundation_type": "Concrete Slab",
        "slab_sizing": "Exact",
        "slab_thickness": 6,
        "apron_depth_ft": 4,
        "stud_spacing_in": 16,
        "rafter_spacing_in": 24,
        "overhang_in": 12,
        "front_overhang_in": 24,
        "door_width": 60,
        "door_height": 72,
        "door_offset": 60,
        "window_width": 24,
        "window_height": 24,
        "window_sill_height": 36,
        "window_offset": 48,
        "siding_color_opt": "Slate Grey",
        "shingle_color_opt": "Charcoal Black",
        "trim_color_opt": "Bright White",
        "enclosed_eaves": False,
        "interior_finish": "Insulation + Drywall",
        "include_electrical": True,
        "electrical_service_amps": 60,
        "feeder_distance_ft": 65,
        "buried_conduit": True,
    },
    "8×8 Minimal Cuts": {
        "width_ft": 8,
        "length_ft": 8,
        "height_ft": 7,
        "roof_style": "Gable",
        "pitch": 4,
        "foundation_type": "Wooden Platform on Skids",
        "stud_spacing_in": 24,
        "rafter_spacing_in": 24,
        "overhang_in": 6,
        "front_overhang_in": 12,
        "door_width": 36,
        "door_height": 72,
        "door_offset": 48,
        "window_width": 18,
        "window_height": 18,
        "window_sill_height": 36,
        "window_offset": 36,
        "show_furniture": False,
        "enclosed_eaves": False,
    },
    "12×16 Gable Workshop": {
        "width_ft": 12,
        "length_ft": 16,
        "height_ft": 9,
        "roof_style": "Gable",
        "pitch": 6,
        "foundation_type": "Concrete Slab",
        "slab_thickness": 6,
        "apron_depth_ft": 0,
        "stud_spacing_in": 16,
        "rafter_spacing_in": 16,
        "overhang_in": 12,
        "front_overhang_in": 18,
        "door_width": 72,
        "door_height": 80,
        "door_offset": 72,
        "window_width": 36,
        "window_height": 36,
        "window_sill_height": 42,
        "window_offset": 96,
        "enclosed_eaves": True,
        "interior_finish": "Insulation + Drywall",
    },
}

PRESET_NAMES = list(PRESETS.keys())


def apply_preset(name: str, base: ShedConfig | None = None) -> ShedConfig:
    """Return a new ShedConfig with preset values applied."""
    if name not in PRESETS:
        raise KeyError(f"Unknown preset: {name}")
    data = PRESETS[name].copy()
    prices = (base.prices if base else PriceConfig())
    cfg = ShedConfig(prices=prices)
    for key, value in data.items():
        if hasattr(cfg, key):
            setattr(cfg, key, value)
    return cfg
