"""Streamlit UI for the Parametric Shed Builder."""

from __future__ import annotations

import io
from pathlib import Path

import streamlit as st
import pandas as pd
from PIL import Image

from bom import (
    build_bom,
    bom_item_key,
    category_cost_totals,
    count_excluded_bom_items,
    foundation_full_total,
    is_bom_item_included,
    sum_bom_total,
)
from config import ShedConfig
from electrical_spec import format_electrical_spec_markdown, format_electrical_spec_plain
from foundation_spec import format_foundation_spec_markdown, format_foundation_spec_plain
from geometry import calculate_shed_geometry
from presets import PRESET_NAMES, apply_preset
from render import draw_shed_3d, generate_openscad_code
from siding_layout import compute_siding_layouts
from site_view import (
    SitePlacement,
    auto_placement_defaults,
    render_site_view,
)

_REPO_ROOT = Path(__file__).resolve().parent
_DEFAULT_SITE_PHOTO = _REPO_ROOT / "assets" / "site_default.jpg"

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Outfit', sans-serif; }
    .metric-card {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.15);
        backdrop-filter: blur(10px);
        margin-bottom: 15px;
    }
    .metric-value { font-size: 28px; font-weight: 700; color: #00E676; }
    .metric-label { font-size: 14px; color: #888888; text-transform: uppercase; letter-spacing: 1px; }
    .section-header {
        font-size: 22px; font-weight: 600; margin-top: 20px; margin-bottom: 10px;
        border-left: 4px solid #00E676; padding-left: 10px;
    }
</style>
"""


def _init_session_defaults() -> None:
    if "config" not in st.session_state:
        st.session_state.config = apply_preset("Portland 16×12 Lean-To DIY")
    if "preset_applied" not in st.session_state:
        st.session_state.preset_applied = None
    if "bom_line_includes" not in st.session_state:
        st.session_state.bom_line_includes: dict[str, bool] = {}
    if "site_placement" not in st.session_state:
        st.session_state.site_placement = SitePlacement()


def _sync_bom_line_includes(bom: list[dict]) -> dict[str, bool]:
    """Ensure every BOM row has a session include flag (default True)."""
    includes = st.session_state.bom_line_includes
    for item in bom:
        key = bom_item_key(item)
        includes.setdefault(key, True)
    return includes


def _sidebar_config() -> ShedConfig:
    cfg: ShedConfig = st.session_state.config
    p = cfg.prices

    st.sidebar.header("📦 Load Preset")
    preset_choice = st.sidebar.selectbox(
        "Configuration Preset",
        PRESET_NAMES,
        index=PRESET_NAMES.index("Portland 16×12 Lean-To DIY"),
        key="preset_select",
    )
    if st.sidebar.button("Apply Preset", use_container_width=True):
        st.session_state.config = apply_preset(preset_choice, cfg)
        st.session_state.preset_applied = preset_choice
        st.rerun()
    cfg = st.session_state.config
    p = cfg.prices

    st.sidebar.header("🖥️ Visualization Mode")
    cfg.visual_mode = st.sidebar.radio(
        "View Mode", ["Framing Mode", "Finished Mode"],
        index=0 if cfg.visual_mode == "Framing Mode" else 1,
    )
    cfg.show_furniture = st.sidebar.checkbox("Show Furniture Layout", value=cfg.show_furniture)
    cfg.enclosed_eaves = st.sidebar.checkbox(
        "Enclosed eaves (soffit)",
        value=cfg.enclosed_eaves,
        help="Adds soffit panels under overhang in Finished Mode; hides exposed rafter tails.",
    )

    st.sidebar.header("⚡ Electrical & Interior")
    cfg.interior_finish = st.sidebar.selectbox(
        "Interior Finish & Insulation",
        ["None", "Insulation Only", "Insulation + Drywall", "Insulation + Pine Shiplap", "Insulation + Sanded Plywood"],
        index=["None", "Insulation Only", "Insulation + Drywall", "Insulation + Pine Shiplap", "Insulation + Sanded Plywood"].index(cfg.interior_finish),
        help="Portland preset recommends Insulation + Drywall for a finished office/bedroom shed.",
    )
    cfg.include_electrical = st.sidebar.checkbox(
        "Include electrical package",
        value=cfg.include_electrical,
        help="Feeder from main panel, subpanel, rough-in, permit, and inspection estimates.",
    )
    with st.sidebar.expander("Electrical options", expanded=cfg.include_electrical):
        cfg.electrical_service_amps = st.selectbox(
            "Subpanel service (amps)",
            [60, 100],
            index=0 if cfg.electrical_service_amps == 60 else 1,
        )
        cfg.feeder_distance_ft = st.slider(
            "Feeder distance — house to shed (ft)",
            20,
            150,
            cfg.feeder_distance_ft,
            step=5,
            help="One-way trench/run length; BOM adds ×2 slack + 10% waste.",
        )
        cfg.buried_conduit = st.checkbox(
            "Buried 1\" PVC conduit (recommended for OR wet climate)",
            value=cfg.buried_conduit,
        )
        p.price_electrical_inspection = st.number_input(
            "Electrical inspection fee ($)",
            value=p.price_electrical_inspection,
        )
        p.price_electrical_permit = st.number_input(
            "Electrical permit fee ($)",
            value=p.price_electrical_permit,
        )
        p.price_licensed_electrician_labor = st.number_input(
            "Licensed electrician labor ($)",
            value=p.price_licensed_electrician_labor,
        )
        p.include_electrician_labor = st.checkbox(
            "Include electrician labor in total",
            value=p.include_electrician_labor,
        )

    st.sidebar.header("📏 Dimensions & Style")
    cfg.width_ft = st.sidebar.slider("Shed Width (Front, ft)", 8, 20, cfg.width_ft, step=1)
    cfg.length_ft = st.sidebar.slider("Shed Length (Side, ft)", 8, 24, cfg.length_ft, step=1)
    cfg.height_ft = st.sidebar.slider("Wall Height (Low Side, ft)", 6, 10, cfg.height_ft, step=1)
    cfg.roof_style = st.sidebar.selectbox("Roof Style", ["Lean-To", "Gable"], index=0 if cfg.roof_style == "Lean-To" else 1)
    cfg.pitch = st.sidebar.slider("Roof Pitch (Rise / 12)", 2, 12, cfg.pitch, step=1)
    cfg.foundation_type = st.sidebar.selectbox(
        "Foundation Type", ["Concrete Slab", "Wooden Platform on Skids"],
        index=0 if cfg.foundation_type == "Concrete Slab" else 1,
    )

    if cfg.foundation_type == "Concrete Slab":
        cfg.slab_sizing = st.sidebar.selectbox(
            "Concrete Slab Sizing",
            ["Exact", "Pro-Builder Offset (-1/2\" all around)"],
            index=0 if cfg.slab_sizing == "Exact" else 1,
        )
        cfg.slab_thickness = st.sidebar.selectbox("Concrete Slab Thickness (in)", [4, 6], index=0 if cfg.slab_thickness == 4 else 1)
        cfg.apron_depth_ft = st.sidebar.slider("Front Concrete Apron (ft)", 0, 8, cfg.apron_depth_ft, step=1)
        with st.sidebar.expander("🏗️ Foundation Spec assumptions"):
            cfg.foundation_spec_no_haul = st.checkbox(
                "No off-site spoil haul (contractor exclusion)",
                value=cfg.foundation_spec_no_haul,
            )
            if cfg.foundation_spec_no_haul:
                cfg.foundation_spec_no_haul_note = st.text_input(
                    "Haul / disposal note (optional)",
                    value=cfg.foundation_spec_no_haul_note,
                    placeholder="e.g. Owner handles spoil on site",
                )
            cfg.foundation_spec_truck_access = st.checkbox(
                "Truck access / chute pour assumed",
                value=cfg.foundation_spec_truck_access,
            )
            cfg.foundation_spec_owner_setback = st.checkbox(
                "Owner confirms final setback",
                value=cfg.foundation_spec_owner_setback,
            )

    st.sidebar.header("🔨 Framing Details")
    cfg.stud_spacing_in = st.sidebar.selectbox("Stud Spacing (On-Center)", [16, 24], index=0 if cfg.stud_spacing_in == 16 else 1)
    cfg.rafter_spacing_in = st.sidebar.selectbox("Rafter Spacing (On-Center)", [16, 24], index=0 if cfg.rafter_spacing_in == 16 else 1)
    cfg.overhang_in = st.sidebar.slider("Roof Side/Back Overhang (in)", 0, 24, cfg.overhang_in, step=2)
    cfg.front_overhang_in = st.sidebar.slider("Front Roof Overhang (Porch Cover, in)", 12, 48, cfg.front_overhang_in, step=2)

    door_max = int(cfg.W)
    window_max = int(cfg.L)

    st.sidebar.header("🚪 Door Opening")
    cfg.door_width = st.sidebar.slider("Door Width (in)", 24, 72, cfg.door_width, step=2)
    cfg.door_height = st.sidebar.slider("Door Height (in)", 60, 96, cfg.door_height, step=2)
    cfg.door_offset = st.sidebar.slider("Door Center Position (from left, in)", 0, door_max, min(cfg.door_offset, door_max), step=2)

    st.sidebar.header("🪟 Window Opening")
    cfg.window_width = st.sidebar.slider("Window Width (in)", 12, 48, cfg.window_width, step=2)
    cfg.window_height = st.sidebar.slider("Window Height (in)", 12, 48, cfg.window_height, step=2)
    cfg.window_sill_height = st.sidebar.slider("Window Sill Height (in)", 24, 60, cfg.window_sill_height, step=2)
    cfg.window_offset = st.sidebar.slider("Window Center Position (from left, in)", 0, window_max, min(cfg.window_offset, window_max), step=2)

    st.sidebar.header("🎨 Styling & Aesthetics")
    cfg.siding_color_opt = st.sidebar.selectbox(
        "Siding Paint Color",
        list(__import__("config").SIDING_COLOR_MAP.keys()),
        index=list(__import__("config").SIDING_COLOR_MAP.keys()).index(cfg.siding_color_opt),
    )
    cfg.shingle_color_opt = st.sidebar.selectbox(
        "Roof Shingle Color",
        list(__import__("config").SHINGLE_COLOR_MAP.keys()),
        index=list(__import__("config").SHINGLE_COLOR_MAP.keys()).index(cfg.shingle_color_opt),
    )
    cfg.trim_color_opt = st.sidebar.selectbox(
        "Trim & Window Frame Color",
        ["Bright White", "Midnight Black", "Natural Redwood", "Match Siding"],
        index=["Bright White", "Midnight Black", "Natural Redwood", "Match Siding"].index(cfg.trim_color_opt),
    )

    st.sidebar.header("💰 Cost Settings ($)")
    p.price_2x4_8 = st.sidebar.number_input("2x4x8' Std Price ($)", value=p.price_2x4_8)
    p.price_2x4_12 = st.sidebar.number_input("2x4x12' Std Price ($)", value=p.price_2x4_12)
    p.price_2x4_16 = st.sidebar.number_input("2x4x16' Std Price ($)", value=p.price_2x4_16)
    p.price_2x4_8_pt = st.sidebar.number_input("2x4x8' PT Price ($)", value=p.price_2x4_8_pt)
    p.price_2x4_12_pt = st.sidebar.number_input("2x4x12' PT Price ($)", value=p.price_2x4_12_pt)
    p.price_2x4_16_pt = st.sidebar.number_input("2x4x16' PT Price ($)", value=p.price_2x4_16_pt)
    p.price_2x6_8 = st.sidebar.number_input("2x6x8' Price ($)", value=p.price_2x6_8)
    p.price_2x6_12 = st.sidebar.number_input("2x6x12' Price ($)", value=p.price_2x6_12)
    p.price_2x6_16 = st.sidebar.number_input("2x6x16' Price ($)", value=p.price_2x6_16)
    p.price_4x4_12 = st.sidebar.number_input("4x4x12' PT Price ($)", value=p.price_4x4_12)
    p.price_plywood = st.sidebar.number_input("4x8 OSB Sheet Price ($)", value=p.price_plywood)
    p.price_jbolt = st.sidebar.number_input("J-Bolt Anchor Cost ($)", value=p.price_jbolt)

    with st.sidebar.expander("💸 Additional Material Prices ($)"):
        p.price_door = st.number_input("Pre-hung Door ($)", value=p.price_door)
        p.price_window = st.number_input("Window Unit ($)", value=p.price_window)
        p.price_t1_11 = st.number_input("T1-11 Siding Sheet ($)", value=p.price_t1_11)
        p.price_osb_3_4 = st.number_input('3/4" OSB (Floor) ($)', value=p.price_osb_3_4)
        p.price_shingles = st.number_input("Shingle Bundle ($)", value=p.price_shingles)
        p.price_felt = st.number_input("Roof Felt Roll ($)", value=p.price_felt)
        p.price_drip_edge = st.number_input("Drip Edge (10') ($)", value=p.price_drip_edge)
        p.price_ridge_cap = st.number_input("Ridge Cap Bundle ($)", value=p.price_ridge_cap)
        p.price_framing_nails = st.number_input("Framing Nails (5lb) ($)", value=p.price_framing_nails)
        p.price_siding_nails = st.number_input("Siding Nails (5lb) ($)", value=p.price_siding_nails)
        p.price_roofing_nails = st.number_input("Roofing Nails (5lb) ($)", value=p.price_roofing_nails)
        p.price_paint = st.number_input("Exterior Paint (Gallon) ($)", value=p.price_paint)
        p.price_housewrap = st.number_input("House Wrap (150 sqft roll) ($)", value=p.price_housewrap)
        p.price_1x4_10 = st.number_input("1x4x10' Corner Trim ($)", value=p.price_1x4_10)
        p.price_1x6_12 = st.number_input("1x6x12' Fascia Trim ($)", value=p.price_1x6_12)
        p.price_ridge_vent = st.number_input("Ridge Vent (4' piece) ($)", value=p.price_ridge_vent)
        p.price_starter_shingles = st.number_input("Starter Shingles Bundle ($)", value=p.price_starter_shingles)
        p.price_ready_mix_yard = st.number_input("Concrete Ready-Mix (per cu yd) ($)", value=p.price_ready_mix_yard)
        p.price_concrete_delivery = st.number_input("Concrete Truck Delivery & Short-Load Fee ($)", value=p.price_concrete_delivery)
        p.price_gravel_ton = st.number_input("Crushed Gravel (per ton) ($)", value=p.price_gravel_ton)
        p.price_fiber_per_cu_yd = st.number_input(
            "Synthetic fiber surcharge (per cu yd) ($)",
            value=p.price_fiber_per_cu_yd,
        )
        p.include_fiber_in_concrete = st.checkbox(
            "Include fiber reinforcement surcharge",
            value=p.include_fiber_in_concrete,
            help="Polypropylene microfiber added at the batch plant for crack control (Fibermesh-type).",
        )
        p.price_vapor_barrier = st.number_input("Poly Vapor Barrier (Roll) ($)", value=p.price_vapor_barrier)
        p.price_slab_excavation = st.number_input("Slab Excavation & Site Prep Fee ($)", value=p.price_slab_excavation)
        p.price_slab_finishing_sqft = st.number_input("Pouring & Finishing Labor (per sq ft) ($)", value=p.price_slab_finishing_sqft)
        p.price_wall_insulation = st.number_input("R-13 Wall Insulation (Roll) ($)", value=p.price_wall_insulation)
        p.price_roof_insulation = st.number_input("R-19 Roof Insulation (Roll) ($)", value=p.price_roof_insulation)
        p.price_drywall_sheet = st.number_input('Drywall Sheet (4\'x8\' 1/2") ($)', value=p.price_drywall_sheet)
        p.price_shiplap_sqft = st.number_input("Pine Shiplap (per sq ft) ($)", value=p.price_shiplap_sqft)
        p.price_sanded_plywood = st.number_input('Sanded Plywood Sheet (4\'x8\' 1/2") ($)', value=p.price_sanded_plywood)
        p.price_drywall_supplies = st.number_input("Drywall Tape & Mud Package ($)", value=p.price_drywall_supplies)
        p.price_subpanel_60a = st.number_input("60A Subpanel ($)", value=p.price_subpanel_60a)
        p.price_feeder_6_3_per_ft = st.number_input("6/3 UF-B feeder ($/ft)", value=p.price_feeder_6_3_per_ft)
        p.price_conduit_1inch_per_ft = st.number_input('1" PVC conduit ($/ft)', value=p.price_conduit_1inch_per_ft)
        p.price_lumber_delivery = st.number_input("Lumber Yard Delivery Fee ($)", value=p.price_lumber_delivery)
        p.price_dumpster_disposal = st.number_input("Dirt/Scrap Disposal Dumpster ($)", value=p.price_dumpster_disposal)
        p.price_diy_tools = st.number_input("DIY Tooling & Consumables Budget ($)", value=p.price_diy_tools)
        p.price_plate_compactor_rental = st.number_input("Plate Compactor Rental ($)", value=p.price_plate_compactor_rental)
        p.price_pump_truck_fee = st.number_input("Concrete Pump Truck Fee ($)", value=p.price_pump_truck_fee)
        p.include_plate_compactor = st.checkbox(
            "Include plate compactor rental",
            value=p.include_plate_compactor,
        )
        p.include_pump_truck = st.checkbox(
            "Include concrete pump truck fee",
            value=p.include_pump_truck,
        )
        p.include_gutters = st.checkbox("Include Rain Gutters & Downspouts", value=p.include_gutters)
        p.include_diy_labor = st.checkbox(
            "Include foundation finishing labor in totals",
            value=p.include_diy_labor,
            help="Off by default. When on, includes slab excavation and finishing labor line items.",
        )

    st.sidebar.header("📊 Cost Categories in Total")
    st.sidebar.caption("Uncheck a category to remove it from the grand total and metrics.")
    p.include_foundation = st.sidebar.checkbox("Foundation (materials & labor)", value=p.include_foundation)
    p.include_framing = st.sidebar.checkbox("Framing", value=p.include_framing)
    p.include_envelope = st.sidebar.checkbox("Envelope (sheathing, siding, roofing, weatherproofing)", value=p.include_envelope)
    p.include_openings = st.sidebar.checkbox("Openings (doors & windows)", value=p.include_openings)
    p.include_finishes = st.sidebar.checkbox("Finishes (trim & interior finish package)", value=p.include_finishes)
    p.include_electrical = st.sidebar.checkbox("Electrical (feeder, panel, permit & inspection)", value=p.include_electrical)
    p.include_logistics = st.sidebar.checkbox("Logistics & Tooling", value=p.include_logistics)
    if cfg.foundation_type == "Concrete Slab":
        p.include_foundation_full = st.sidebar.checkbox(
            "Show Foundation (full) metric",
            value=p.include_foundation_full,
            help="Adds a second metric: Foundation materials/labor plus J-bolts, PT sole plates, sill sealer, and sill pan.",
        )

    st.session_state.config = cfg
    return cfg


def _render_disclaimers(config: ShedConfig) -> None:
    st.info(
        "**Planning estimates only** — not stamped engineering drawings or permit-ready plans. "
        "Verify all dimensions, loads, and code requirements with your local building department "
        "before construction."
    )
    if config.footprint_sq_ft <= 200:
        st.info(
            "**Portland, OR note:** Accessory structures under **200 sq ft** may qualify for "
            "simplified permit rules (check current City of Portland Bureau of Development Services "
            "requirements for your site and zoning)."
        )
    if config.include_electrical:
        st.warning(
            "**Electrical:** Work must be performed by a **licensed electrician** where required by "
            "Oregon law. **Owner obtains permit** and schedules inspections with the City of Portland "
            "(or local AHJ). Verify feeder sizing, panel capacity, trench depth, GFCI/AFCI, and "
            "detached-structure grounding against current Oregon Electrical Specialty Code."
        )


def _render_validation(config: ShedConfig) -> None:
    door_ok, door_msg = config.door_validation()
    if not door_ok:
        st.sidebar.error(f"⚠️ {door_msg}")
    win_ok, win_msg = config.window_validation()
    if not win_ok:
        st.sidebar.error(f"⚠️ {win_msg}")


def _category_toggle_attr(label: str) -> str:
    return {
        "Foundation": "include_foundation",
        "Framing": "include_framing",
        "Envelope": "include_envelope",
        "Openings": "include_openings",
        "Finishes": "include_finishes",
        "Electrical": "include_electrical",
        "Logistics": "include_logistics",
    }[label]


def _load_default_site_photo_bytes() -> bytes | None:
    if _DEFAULT_SITE_PHOTO.is_file():
        return _DEFAULT_SITE_PHOTO.read_bytes()
    return None


def _render_electrical_spec_tab(config: ShedConfig) -> None:
    st.markdown("<div class='section-header'>Electrical Rough-In Specification</div>", unsafe_allow_html=True)
    st.markdown(
        "Scope summary for your electrician — feeder, subpanel, devices, grounding, "
        "and inspection milestones."
    )
    if not config.include_electrical:
        st.warning("Enable **Include electrical package** in the sidebar to generate this specification.")
        return

    md_spec = format_electrical_spec_markdown(config)
    plain_spec = format_electrical_spec_plain(config)

    st.markdown(md_spec)
    st.divider()

    col_dl, col_copy = st.columns(2)
    with col_dl:
        st.download_button(
            "💾 Download electrical_spec.md",
            md_spec.encode("utf-8"),
            "electrical_spec.md",
            "text/markdown",
            use_container_width=True,
        )
        st.download_button(
            "💾 Download electrical_spec.txt",
            plain_spec.encode("utf-8"),
            "electrical_spec.txt",
            "text/plain",
            use_container_width=True,
        )
    with col_copy:
        st.caption("Copy plain-text spec for email:")
        st.code(plain_spec, language=None)


def _render_foundation_spec_tab(config: ShedConfig) -> None:
    st.markdown("<div class='section-header'>Concrete Contractor Specification</div>", unsafe_allow_html=True)
    st.markdown(
        "Professional pour spec derived from your current sidebar settings — "
        "send to your concrete contractor for quoting and layout."
    )
    if config.foundation_type != "Concrete Slab":
        st.warning(
            f"Foundation type is **{config.foundation_type}**. "
            "Select **Concrete Slab** in the sidebar to generate a slab specification."
        )
        return

    md_spec = format_foundation_spec_markdown(config)
    plain_spec = format_foundation_spec_plain(config)

    st.markdown(md_spec)
    st.divider()

    col_dl, col_copy = st.columns(2)
    with col_dl:
        st.download_button(
            "💾 Download foundation_spec.md",
            md_spec.encode("utf-8"),
            "foundation_spec.md",
            "text/markdown",
            use_container_width=True,
        )
        st.download_button(
            "💾 Download foundation_spec.txt",
            plain_spec.encode("utf-8"),
            "foundation_spec.txt",
            "text/plain",
            use_container_width=True,
        )
    with col_copy:
        st.caption("Copy plain-text spec for email:")
        st.code(plain_spec, language=None)
        st.caption("Select all in the box above (⌘/Ctrl+A) and copy (⌘/Ctrl+C) to paste into email.")


def _render_site_plan_tab(config: ShedConfig) -> None:
    st.markdown("<div class='section-header'>Site Plan — Backyard Photo Overlay</div>", unsafe_allow_html=True)
    st.markdown(
        "Upload a photo of your lot and overlay the shed **footprint** from your current "
        "configuration. Drag sliders to align scale and position with fence lines — "
        "manual placement only (no auto-detect)."
    )

    default_bytes = _load_default_site_photo_bytes()
    uploaded = st.file_uploader(
        "Site photo (JPG/PNG)",
        type=["jpg", "jpeg", "png"],
        key="site_photo_upload",
    )
    if uploaded is not None:
        image_source = uploaded.getvalue()
        img_w, img_h = Image.open(io.BytesIO(image_source)).size
    elif default_bytes is not None:
        image_source = default_bytes
        img_w, img_h = Image.open(io.BytesIO(image_source)).size
        st.caption("Using bundled default photo (`assets/site_default.jpg`).")
    else:
        st.warning("Upload a site photo or add `assets/site_default.jpg` to the repo.")
        return

    placement: SitePlacement = st.session_state.site_placement
    if not st.session_state.get("site_placement_initialized"):
        st.session_state.site_placement = auto_placement_defaults(img_w, img_h, config)
        st.session_state.site_placement_initialized = True
        placement = st.session_state.site_placement

    col_ctrl, col_preview = st.columns([1, 2])
    with col_ctrl:
        st.subheader("Placement")
        if st.button("Auto-place in corner", use_container_width=True, key="site_auto_place"):
            st.session_state.site_placement = auto_placement_defaults(img_w, img_h, config)
            st.rerun()

        placement.feet_per_pixel = st.slider(
            "Scale (feet per pixel)",
            min_value=0.01,
            max_value=0.2,
            value=float(min(max(placement.feet_per_pixel, 0.01), 0.2)),
            step=0.005,
            format="%.3f",
            help="Smaller = larger shed on photo. Tune until footprint matches your lot.",
            key="site_feet_per_pixel",
        )
        placement.corner_x = st.slider(
            "Fence corner X (px)",
            min_value=0,
            max_value=img_w,
            value=int(min(max(placement.corner_x, 0), img_w)),
            key="site_corner_x",
        )
        placement.corner_y = st.slider(
            "Fence corner Y (px)",
            min_value=0,
            max_value=img_h,
            value=int(min(max(placement.corner_y, 0), img_h)),
            key="site_corner_y",
        )
        placement.rotation_deg = st.selectbox(
            "Rotation (fence alignment)",
            options=[0, 90, 180, 270],
            index=[0, 90, 180, 270].index(placement.rotation_deg)
            if placement.rotation_deg in (0, 90, 180, 270)
            else 0,
            key="site_rotation",
        )
        placement.offset_fence_a_ft = st.slider(
            "Offset along fence A (ft)",
            min_value=0.0,
            max_value=10.0,
            value=float(placement.offset_fence_a_ft),
            step=0.5,
            key="site_offset_a",
        )
        placement.offset_fence_b_ft = st.slider(
            "Offset along fence B (ft)",
            min_value=0.0,
            max_value=10.0,
            value=float(placement.offset_fence_b_ft),
            step=0.5,
            key="site_offset_b",
        )
        st.session_state.site_placement = placement

    sq_ft = config.footprint_sq_ft
    dim_line = f"**{config.width_ft}' × {config.length_ft}'** ({sq_ft:.0f} sq ft)"
    if config.foundation_type == "Concrete Slab" and config.apron_depth_ft > 0:
        dim_line += f" · **{config.apron_depth_ft}'** front apron"
    st.info(
        f"{dim_line} — "
        f"Front / door wall is the **high side** on a lean-to, typically facing the yard."
    )

    with col_preview:
        import matplotlib.pyplot as plt

        fig = render_site_view(config, image_source, placement)
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)


def _render_metrics(config: ShedConfig, bom: list, meta: dict, line_includes: dict[str, bool]) -> None:
    prices = config.prices
    total_cost = sum_bom_total(bom, prices, line_includes)
    excluded_count = count_excluded_bom_items(bom, prices, line_includes)
    cat_totals = category_cost_totals(bom, prices, line_includes)

    subtext = ""
    if excluded_count:
        subtext = f'<div style="font-size:13px;color:#888;margin-top:6px;">{excluded_count} item{"s" if excluded_count != 1 else ""} excluded from total</div>'

    st.markdown(
        f'<div class="metric-card"><div class="metric-value">${total_cost:,.2f}</div>'
        f'<div class="metric-label">Estimated Materials Cost (Included Items)</div>{subtext}</div>',
        unsafe_allow_html=True,
    )

    cols = st.columns(7)
    labels = ["Foundation", "Framing", "Envelope", "Openings", "Finishes", "Electrical", "Logistics"]
    for col, label in zip(cols, labels):
        with col:
            value = cat_totals.get(label, 0)
            delta = "excluded" if not getattr(prices, _category_toggle_attr(label), True) else None
            st.metric(label, f"${value:,.0f}", delta=delta, delta_color="off")

    if config.foundation_type == "Concrete Slab" and prices.include_foundation_full:
        full_foundation = foundation_full_total(bom, prices, line_includes)
        st.markdown(
            f'<div class="metric-card"><div class="metric-value">${full_foundation:,.2f}</div>'
            f'<div class="metric-label">Foundation (Full) — Slab + J-Bolts, PT Plates, Sill Sealer</div></div>',
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f'<div class="metric-card"><div class="metric-value">{meta["total_bolts"]}</div>'
            f'<div class="metric-label">Foundation J-Bolts</div></div>',
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'<div class="metric-card"><div class="metric-value">{meta["total_plywood_sheets"]} Sheets</div>'
            f'<div class="metric-label">Plywood (OSB 4×8)</div></div>',
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f'<div class="metric-card"><div class="metric-value">{len(meta["raw_cut_list"])}</div>'
            f'<div class="metric-label">Framing Cuts</div></div>',
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f'<div class="metric-card"><div class="metric-value">{sum(meta["lumber_counts"].values())}</div>'
            f'<div class="metric-label">Stock Boards Ordered</div></div>',
            unsafe_allow_html=True,
        )

    if config.roof_style == "Lean-To":
        st.info(
            f"📐 **Calculated Wall Heights:** High Side (Front) = **{config.height_ft + config.Rise/12:.1f} ft** "
            f"({int(config.H + config.Rise)}\") | Low Side (Back) = **{config.height_ft:.1f} ft** ({int(config.H)}\")"
        )
    else:
        peak = config.H + (config.W / 2 * (config.pitch / 12.0))
        st.info(
            f"📐 **Calculated Wall Heights:** Front & Back = **{config.height_ft:.1f} ft** | "
            f"Peak = **{peak/12:.1f} ft**"
        )


def run_app() -> None:
    st.set_page_config(
        page_title="🏡 Premium Parametric Shed Builder",
        page_icon="🏡",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    _init_session_defaults()

    st.title("🏡 Premium Parametric Shed Builder & Material Estimator")
    st.markdown(
        "Draft your custom backyard shed, inspect the 3D framing layout, "
        "optimize your lumber cut list, and export files for building."
    )

    config = _sidebar_config()
    _render_validation(config)
    _render_disclaimers(config)

    elements = calculate_shed_geometry(config)
    lumber_bom, meta = build_bom(config, elements)
    line_includes = _sync_bom_line_includes(lumber_bom)
    packing_results = meta["packing_results"]
    openscad_output = generate_openscad_code(elements, config)

    _render_metrics(config, lumber_bom, meta, line_includes)

    tab_3d, tab_site, tab_bom, tab_foundation, tab_electrical, tab_cuts, tab_siding, tab_openscad = st.tabs([
        "🖥️ Interactive 3D Model",
        "📍 Site Plan",
        "📋 Bill of Materials",
        "🏗️ Foundation Spec",
        "⚡ Electrical Spec",
        "🪚 Lumber Cut List",
        "🧱 Siding Layout",
        "🛠️ OpenSCAD Code Exporter",
    ])

    with tab_3d:
        st.markdown("<div class='section-header'>Interactive 3D Framing Visualizer</div>", unsafe_allow_html=True)
        st.markdown("_Orbit, pan, and zoom. Toggle legend categories to inspect framing._")
        fig = draw_shed_3d(
            elements, config.visual_mode, config.siding_hex, config.shingle_hex,
            config.trim_hex, config.enclosed_eaves,
        )
        st.plotly_chart(fig, use_container_width=True)

    with tab_site:
        _render_site_plan_tab(config)

    with tab_bom:
        st.markdown("<div class='section-header'>Bill of Materials</div>", unsafe_allow_html=True)
        prices = config.prices
        bom_display = []
        for item in lumber_bom:
            key = bom_item_key(item)
            included = is_bom_item_included(item, prices, line_includes)
            row = dict(item)
            row["Include"] = included
            bom_display.append(row)
        bom_df = pd.DataFrame(bom_display)
        column_order = ["Include", "Category", "Item Description", "Qty", "Unit Cost", "Total Cost"]
        bom_df = bom_df[[c for c in column_order if c in bom_df.columns]]

        st.dataframe(bom_df, use_container_width=True, hide_index=True)

        with st.expander("Customize line items (include / exclude from total)"):
            st.caption("Uncheck items to remove them from the grand total and category metrics for this session.")
            if st.button("Include all line items", use_container_width=True):
                for item in lumber_bom:
                    line_includes[bom_item_key(item)] = True
                st.rerun()
            for idx, item in enumerate(lumber_bom):
                key = bom_item_key(item)
                cost = float(item["Total Cost"])
                line_includes[key] = st.checkbox(
                    f"{item['Item Description']} (${cost:,.2f})",
                    value=line_includes.get(key, True),
                    key=f"bom_inc_{idx}",
                )

        st.download_button(
            "💾 Download Bill of Materials (CSV)",
            bom_df.to_csv(index=False).encode("utf-8"),
            "shed_bill_of_materials.csv",
            "text/csv",
        )
        included_total = sum_bom_total(lumber_bom, prices, line_includes)
        full_total = sum_bom_total(lumber_bom)
        excluded = count_excluded_bom_items(lumber_bom, prices, line_includes)
        caption = f"Included line-item total: ${included_total:,.2f}"
        if excluded:
            caption += f" ({excluded} excluded; full BOM ${full_total:,.2f})"
        st.caption(caption)

    with tab_foundation:
        _render_foundation_spec_tab(config)

    with tab_electrical:
        _render_electrical_spec_tab(config)

    with tab_cuts:
        st.markdown("<div class='section-header'>Lumber Cut List & Bin Optimization</div>", unsafe_allow_html=True)
        cut_list_rows = []
        for size, bins in packing_results.items():
            for board_idx, b in enumerate(bins, start=1):
                cuts_str = " | ".join(f'{c}"' for c in b["used"])
                waste_pct = (b["remaining"] / b["stock_len_in"]) * 100.0
                cut_list_rows.append({
                    "Lumber Size": size,
                    "Board Number": f"Board #{board_idx}",
                    "Stock Length (ft)": b["stock_len_ft"],
                    "Cuts (inches)": cuts_str,
                    "Waste (inches)": round(b["remaining"], 2),
                    "Waste (%)": round(waste_pct, 1),
                })
        cuts_df = pd.DataFrame(cut_list_rows)
        st.dataframe(cuts_df, use_container_width=True, hide_index=True)
        st.download_button(
            "💾 Download Lumber Cut List (CSV)",
            cuts_df.to_csv(index=False).encode("utf-8"),
            "shed_lumber_cut_list.csv",
            "text/csv",
        )

    with tab_siding:
        st.markdown("<div class='section-header'>Siding Layout & Assembly</div>", unsafe_allow_html=True)
        st.write("Per-wall breakdown of full 4×8 T1-11 sheets vs rips, with cut labels for slopes and openings.")
        layouts = compute_siding_layouts(config)
        summary_df = pd.DataFrame([
            {
                "Wall": w.wall_name,
                "Full 4×8 Sheets": w.full_sheets,
                "Rips / Partial": w.rips,
                "Total Pieces": w.total_pieces,
            }
            for w in layouts
        ])
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        for wall in layouts:
            with st.expander(f"{wall.wall_name} — cut detail"):
                st.text(wall.schematic)

    with tab_openscad:
        st.markdown("<div class='section-header'>OpenSCAD Parametric Code Exporter</div>", unsafe_allow_html=True)
        st.download_button(
            "💾 Download OpenSCAD (.scad) File",
            openscad_output,
            "parametric_shed_frame.scad",
            "text/x-scad",
        )
        st.code(openscad_output, language="scad")
