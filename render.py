"""3D Plotly rendering and OpenSCAD export."""

from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go

from config import ShedConfig
from geometry import FURNITURE_CATEGORIES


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

    def add_seam_lines(self, seam_lines):
        for p1, p2 in seam_lines:
            self.x.extend([p1[0], p2[0], None])
            self.y.extend([p1[1], p2[1], None])
            self.z.extend([p1[2], p2[2], None])

def _finished_mode_draw_rank(cat_name: str) -> int:
    """Lower rank draws first so siding/roof paint over interior furniture."""
    if cat_name in FURNITURE_CATEGORIES:
        return 0
    if cat_name in ("Floor Plate", "Floor"):
        return 1
    if cat_name in ("Door Panel", "Window Panel"):
        return 2
    if cat_name in ("Siding", "Roof Shingles", "Fascia Trim", "Roof", "Soffit"):
        return 3
    return 2


def draw_shed_3d(elements, visual_mode, siding_hex, shingle_hex, trim_hex, enclosed_eaves=False):
    fig = go.Figure()
    scale = 1.0 / 12.0
    
    # Filter elements to render based on View Mode
    if visual_mode == "Framing Mode":
        filtered_elements = [el for el in elements if el["cat"] not in ["Siding", "Roof Shingles", "Door Panel", "Window Panel", "Fascia Trim", "Soffit"]]
    else:
        finished_cats = ["Siding", "Roof Shingles", "Door Panel", "Window Panel", "Floor Plate", "Bed Frame", "Bed Mattress", "Pillows", "Nightstand", "Decor", "Fascia Trim", "Roof", "Soffit"]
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
        
    category_items = list(categories.items())
    if visual_mode == "Finished Mode":
        category_items.sort(
            key=lambda item: (_finished_mode_draw_rank(item[0][0]), item[0][0], item[0][1])
        )

    for (cat_name, sub_size), el_list in category_items:
        mesh = MeshBuilder()
        wire = WireframeBuilder()
        
        color = el_list[0]["color"]
        opacity = 0.85
        if cat_name == "Floor Plate":
            opacity = 0.35 if sub_size == "Plywood" else 0.5
        elif cat_name == "Window Panel" and sub_size == "Glass":
            opacity = 0.4
        elif cat_name in FURNITURE_CATEGORIES:
            opacity = 1.0
        elif cat_name in ["Roof Shingles", "Siding", "Fascia Trim", "Roof", "Soffit"]:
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
            elif cat_name == "Soffit":
                color = "#E8E4DF"

        if enclosed_eaves and visual_mode == "Finished Mode" and cat_name == "Roof":
            el_list = [el for el in el_list if "Rafter" not in el.get("name", "")]

        for el in el_list:
            if el.get("type") == "triangle":
                p1_scaled = [c * scale for c in el["p1"]]
                p2_scaled = [c * scale for c in el["p2"]]
                p3_scaled = [c * scale for c in el["p3"]]
                mesh.add_triangle(p1_scaled, p2_scaled, p3_scaled)
                if cat_name != "Siding":
                    wire.add_triangle_edges(p1_scaled, p2_scaled, p3_scaled)
            elif el.get("type") == "quad":
                p1_scaled = [c * scale for c in el["p1"]]
                p2_scaled = [c * scale for c in el["p2"]]
                p3_scaled = [c * scale for c in el["p3"]]
                p4_scaled = [c * scale for c in el["p4"]]
                mesh.add_triangle(p1_scaled, p2_scaled, p3_scaled)
                mesh.add_triangle(p1_scaled, p3_scaled, p4_scaled)
                if cat_name == "Siding":
                    # Seams are wireframe only; siding quads abut flush (no coord gap).
                    seams = el.get("panel_seam_lines")
                    if seams:
                        scaled_seams = [
                            ([c * scale for c in a], [c * scale for c in b])
                            for a, b in seams
                        ]
                        wire.add_seam_lines(scaled_seams)
                    else:
                        wire.add_quad_edges(p1_scaled, p2_scaled, p3_scaled, p4_scaled)
                elif cat_name == "Soffit":
                    wire.add_quad_edges(p1_scaled, p2_scaled, p3_scaled, p4_scaled)
                else:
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
        
        seam_line_style = dict(color="rgba(20,20,30,0.85)", width=3)
        if cat_name == "Siding" and visual_mode == "Finished Mode":
            seam_line_style = dict(color="rgba(255,255,255,0.45)", width=2.5)
        elif cat_name == "Soffit":
            seam_line_style = dict(color="rgba(120,120,120,0.6)", width=1.5)

        fig.add_trace(go.Scatter3d(
            x=wire.x, y=wire.y, z=wire.z,
            mode='lines',
            line=seam_line_style,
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


def generate_openscad_code(elements, config):
    scad_code = []
    scad_code.append("// 🏡 Parametric Shed Model generated by Python Shed Builder")
    scad_code.append(f"// Dimensions: Width={config.W}in, Length={config.L}in, Wall Height={config.H}in")
    scad_code.append(f"// Roof Style={config.roof_style}, Foundation={config.foundation_type}")
    scad_code.append(f"// Roof Pitch={config.pitch}/12\n")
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
