"""Electrical rough-in specification for licensed electrician quoting."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from bom import _feeder_wire_length_ft

if TYPE_CHECKING:
    from config import ShedConfig


def compute_electrical_spec(config: ShedConfig) -> dict[str, Any]:
    """Structured electrical scope derived from ShedConfig."""
    amps = config.electrical_service_amps
    feeder_ft = _feeder_wire_length_ft(config.feeder_distance_ft)
    footprint = config.footprint_sq_ft
    outlet_count = 6 if footprint >= 150 else 4
    circuit_count = 2 if amps >= 100 else 2

    return {
        "include_electrical": config.include_electrical,
        "service_amps": amps,
        "feeder_distance_ft": config.feeder_distance_ft,
        "feeder_wire_ft": feeder_ft,
        "buried_conduit": config.buried_conduit,
        "subpanel_spaces": "6–12",
        "outlet_count": outlet_count,
        "switch_count": 2,
        "light_fixture_count": 2,
        "gfci_required": True,
        "afci_branch_required": True,
        "trench_depth_in": 24 if config.buried_conduit else 18,
        "disconnect_at_shed": True,
        "ground_rod_required": True,
        "branch_circuit_count": circuit_count,
        "width_ft": config.width_ft,
        "length_ft": config.length_ft,
    }


def format_electrical_spec_markdown(config: ShedConfig) -> str:
    """Markdown electrical scope for download / email."""
    if not config.include_electrical:
        return (
            "# Electrical Scope — Not Included\n\n"
            "Enable **Include electrical package** in the sidebar to generate "
            "a feeder and subpanel specification."
        )

    spec = compute_electrical_spec(config)
    conduit_note = (
        '1" PVC schedule 40 in trench (18–24" deep, OR wet climate)'
        if spec["buried_conduit"]
        else "6/3 UF-B direct bury (minimum 24\" depth per NEC)"
    )

    lines = [
        "# Electrical Rough-In Specification",
        "",
        f"**Structure:** {spec['width_ft']}' × {spec['length_ft']}' detached accessory building",
        f"**Service:** {spec['service_amps']}A subpanel feed from main dwelling panel",
        "",
        "## Feeder (main panel → shed)",
        "",
        f"- **Distance (house to shed):** {spec['feeder_distance_ft']} ft (one-way, owner to verify in field)",
        f"- **Feeder length ordered:** {spec['feeder_wire_ft']} lf (×2 slack + 10% waste)",
        f"- **Conductor:** 6/3 UF-B copper (or 2-2-2-4 AL direct bury if approved by AHJ)",
        f"- **Routing:** {conduit_note}",
        f"- **Main breaker:** 2-pole {spec['service_amps']}A in dwelling panel",
        f"- **Subpanel:** {spec['service_amps']}A load center, {spec['subpanel_spaces']} spaces, "
        "main lug or main breaker as required",
        "- **Disconnect:** Listed disconnect or main breaker at shed within sight of panel",
        "",
        "## Grounding (detached structure)",
        "",
        "- **Ground rod:** 5/8\" × 8' driven at shed; bond to subpanel ground bar",
        "- **Equipment ground:** #6 copper (or per NEC table) with feeder",
        "",
        "## Branch Circuits (rough-in)",
        "",
        f"- **Circuits:** {spec['branch_circuit_count']} × 20A general-purpose (12/2 NM-B)",
        f"- **Outlets:** {spec['outlet_count']} duplex receptacles (count per layout on site)",
        f"- **Switches:** {spec['switch_count']} single-pole",
        f"- **Lighting:** {spec['light_fixture_count']} LED fixtures",
        "- **GFCI:** Required on all receptacles (shed office / bedroom use)",
        "- **AFCI:** Branch circuit AFCI protection where required by Oregon Residential Code",
        "",
        "## Subpanel Location",
        "",
        "- Mount near entry / high side (front wall), min 36\" clear in front",
        "- Keep panel accessible; avoid storage in required working space",
        "",
        "## Permits & Inspection",
        "",
        "- Owner obtains electrical permit from City of Portland BDS (or jurisdiction)",
        "- **Rough-in inspection** before cover / insulation close-in",
        "- **Final inspection** after devices and labeling complete",
        "",
        "## Exclusions",
        "",
        "- Structural engineering stamp",
        "- Utility service upgrade beyond existing main panel capacity",
        "- Low-voltage, data, or solar (not in scope)",
        "",
        "---",
        "*Planning estimate — licensed electrician must verify field conditions, "
        "panel capacity, and local amendments before work.*",
    ]
    return "\n".join(lines)


def format_electrical_spec_plain(config: ShedConfig) -> str:
    """Plain-text version of electrical spec."""
    md = format_electrical_spec_markdown(config)
    return md.replace("# ", "").replace("## ", "").replace("**", "").replace("*", "")
