# Parametric Shed Builder

Streamlit app for designing backyard sheds: 3D framing visualization, bill of materials, lumber cut list optimization, siding layout, **Site Plan** photo overlay, **Foundation Spec** contractor deliverable, and OpenSCAD export.

## Install

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

For development and tests:

```bash
pip install -r requirements-dev.txt
```

## Run

```bash
streamlit run app.py
```

## Presets

Use the sidebar **Load Preset** control:

- **Portland 16×12 Lean-To DIY** — default concrete slab lean-to with porch apron (16'×16' pour footprint; 6×6 welded wire mesh); **Insulation + Drywall** interior and **electrical package** (60A subpanel feed, permit & inspection estimates) enabled by default
- **8×8 Minimal Cuts** — compact gable on skids, 24" OC framing
- **12×16 Gable Workshop** — larger gable with enclosed soffit option

Click **Apply Preset** to reset all dimension and style sliders.

## Project layout

| Module | Purpose |
|--------|---------|
| `app.py` | Thin Streamlit entry point |
| `ui.py` | Sidebar controls, tabs, disclaimers |
| `config.py` | `ShedConfig` dataclass and validation |
| `geometry.py` | Framing geometry generation |
| `cuts.py` | Cut list and bin packing |
| `bom.py` | Bill of materials and cost categories |
| `render.py` | Plotly 3D and OpenSCAD export |
| `site_view.py` | Backyard photo footprint overlay (Site Plan tab) |
| `siding_layout.py` | Exterior panel cut planning |
| `presets.py` | Named configuration presets |
| `foundation_spec.py` | Concrete contractor pour specification (welded wire mesh reinforcement) |
| `electrical_spec.py` | Electrical rough-in scope for licensed electrician (feeder, subpanel, GFCI) |

### Interior & electrical packages

Use the sidebar **Electrical & Interior** section:

- **Interior finish** — R-13 wall batts, R-19 ceiling (lean-to sloped ceiling area), drywall or alternate finishes
- **Electrical package** — 6/3 UF-B feeder from main panel, subpanel, rough-in kit, ground rod, permit and inspection line items; optional licensed electrician labor

Download **electrical_spec.md** from the **Electrical Spec** tab when the package is enabled.

## Tests

```bash
pytest
```

## Disclaimers

All outputs are **planning estimates only** — not stamped drawings. Check local building codes and permit requirements before construction. For Portland, OR, structures **≤200 sq ft** may have simplified permit paths (verify with the City).
