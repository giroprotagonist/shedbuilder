"""Site plan overlay: shed footprint on a backyard photo."""

from __future__ import annotations

import math
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Union

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Polygon
from PIL import Image

from config import ShedConfig

ImageSource = Union[str, Path, bytes, bytearray, BinaryIO]


@dataclass
class SitePlacement:
    """Pixel-space placement of the shed footprint on a site photo."""

    feet_per_pixel: float = 0.06
    corner_x: float = 0.0
    corner_y: float = 0.0
    rotation_deg: int = 0
    offset_fence_a_ft: float = 2.0
    offset_fence_b_ft: float = 2.0


def _load_image_array(image_bytes_or_path: ImageSource) -> tuple[np.ndarray, int, int]:
    """Load image as RGB numpy array; return (array, width, height)."""
    if isinstance(image_bytes_or_path, (str, Path)):
        img = Image.open(image_bytes_or_path).convert("RGB")
    elif isinstance(image_bytes_or_path, (bytes, bytearray)):
        img = Image.open(BytesIO(image_bytes_or_path)).convert("RGB")
    else:
        img = Image.open(image_bytes_or_path).convert("RGB")
    arr = np.asarray(img)
    height, width = arr.shape[:2]
    return arr, width, height


def _fence_unit_vectors(rotation_deg: int) -> tuple[np.ndarray, np.ndarray]:
    """Return unit vectors for fence legs A (+x at 0°) and B (+y at 0°) in image space."""
    theta = math.radians(rotation_deg)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    fence_a = np.array([cos_t, sin_t], dtype=float)
    fence_b = np.array([-sin_t, cos_t], dtype=float)
    return fence_a, fence_b


def _ft_to_px(feet: float, feet_per_pixel: float) -> float:
    return feet / feet_per_pixel


def compute_footprint_polygon(
    config: ShedConfig,
    placement: SitePlacement,
) -> np.ndarray:
    """
    Return shed footprint as 4 (x, y) pixel points (closed polygon order).

    Anchor sits at the fence corner plus offsets; width runs along fence A,
    length along fence B. Front (door / high lean-to wall) is the edge opposite
    the anchor corner.
    """
    fence_a, fence_b = _fence_unit_vectors(placement.rotation_deg)
    anchor = np.array(
        [
            placement.corner_x
            + _ft_to_px(placement.offset_fence_a_ft, placement.feet_per_pixel) * fence_a[0]
            + _ft_to_px(placement.offset_fence_b_ft, placement.feet_per_pixel) * fence_b[0],
            placement.corner_y
            + _ft_to_px(placement.offset_fence_a_ft, placement.feet_per_pixel) * fence_a[1]
            + _ft_to_px(placement.offset_fence_b_ft, placement.feet_per_pixel) * fence_b[1],
        ],
        dtype=float,
    )
    w_px = _ft_to_px(config.width_ft, placement.feet_per_pixel)
    l_px = _ft_to_px(config.length_ft, placement.feet_per_pixel)

    p0 = anchor
    p1 = anchor + w_px * fence_a
    p2 = p1 + l_px * fence_b
    p3 = anchor + l_px * fence_b
    return np.array([p0, p1, p2, p3], dtype=float)


def compute_apron_polygon(
    config: ShedConfig,
    placement: SitePlacement,
    footprint: np.ndarray | None = None,
) -> np.ndarray | None:
    """Return apron rectangle attached to front edge, or None if not applicable."""
    if config.foundation_type != "Concrete Slab" or config.apron_depth_ft <= 0:
        return None
    if footprint is None:
        footprint = compute_footprint_polygon(config, placement)
    fence_a, fence_b = _fence_unit_vectors(placement.rotation_deg)
    front_p1 = footprint[1]
    front_p2 = footprint[2]
    apron_px = _ft_to_px(config.apron_depth_ft, placement.feet_per_pixel)
    outward = fence_b.copy()
    a0 = front_p1
    a1 = front_p2
    a2 = front_p2 + apron_px * outward
    a3 = front_p1 + apron_px * outward
    return np.array([a0, a1, a2, a3], dtype=float)


def auto_placement_defaults(
    image_width: int,
    image_height: int,
    config: ShedConfig | None = None,
) -> SitePlacement:
    """
    Reasonable preset for an L-shaped fence corner with cleared dirt patch.

    Tuned for a typical phone photo: fence corner lower-right of frame, shed
    tucked into the corner with small setbacks from each fence leg.
    """
    _ = config
    return SitePlacement(
        feet_per_pixel=0.055,
        corner_x=image_width * 0.72,
        corner_y=image_height * 0.68,
        rotation_deg=0,
        offset_fence_a_ft=2.0,
        offset_fence_b_ft=2.0,
    )


def render_site_view(
    config: ShedConfig,
    image_bytes_or_path: ImageSource,
    placement: SitePlacement | None = None,
) -> Figure:
    """Render site photo with shed footprint and optional apron overlay."""
    img_arr, img_w, img_h = _load_image_array(image_bytes_or_path)
    if placement is None:
        placement = auto_placement_defaults(img_w, img_h, config)

    footprint = compute_footprint_polygon(config, placement)
    apron = compute_apron_polygon(config, placement, footprint)

    fig, ax = plt.subplots(figsize=(12, 8))
    ax.imshow(img_arr, origin="upper")
    ax.set_xlim(0, img_w)
    ax.set_ylim(img_h, 0)
    ax.set_aspect("equal")
    ax.axis("off")

    siding_rgba = _hex_to_rgba(config.siding_hex, alpha=0.45)
    ax.add_patch(
        Polygon(
            footprint,
            closed=True,
            facecolor=siding_rgba,
            edgecolor=config.trim_hex,
            linewidth=2.5,
            label="Shed footprint",
        )
    )

    if apron is not None:
        ax.add_patch(
            Polygon(
                apron,
                closed=True,
                facecolor=(0.75, 0.75, 0.78, 0.55),
                edgecolor="#555555",
                linewidth=2,
                hatch="///",
                label="Concrete apron",
            )
        )

    _label_edge(ax, footprint[0], footprint[1], f"{config.width_ft}' (front width)")
    _label_edge(ax, footprint[1], footprint[2], f"{config.length_ft}' (side length)")

    front_mid = (footprint[1] + footprint[2]) / 2.0
    fence_a, fence_b = _fence_unit_vectors(placement.rotation_deg)
    door_tip = front_mid + 18 * fence_b
    ax.annotate(
        "FRONT / DOOR\n(lean-to high wall)",
        xy=(front_mid[0], front_mid[1]),
        xytext=(door_tip[0], door_tip[1]),
        fontsize=9,
        color="white",
        weight="bold",
        ha="center",
        arrowprops=dict(arrowstyle="->", color="white", lw=1.5),
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#1a1a1a", alpha=0.75, edgecolor="none"),
    )

    ax.scatter(
        [placement.corner_x],
        [placement.corner_y],
        c="#FF5722",
        s=80,
        zorder=5,
        label="Fence corner",
    )

    title = (
        f"{config.width_ft}' × {config.length_ft}' shed — "
        f"{config.footprint_sq_ft:.0f} sq ft"
    )
    if config.roof_style == "Lean-To":
        title += " | Lean-to: high wall on front (yard side)"
    ax.set_title(title, fontsize=12, pad=10)

    fig.tight_layout()
    return fig


def _hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (r, g, b, alpha)


def _label_edge(ax, p_start: np.ndarray, p_end: np.ndarray, text: str) -> None:
    mid = (p_start + p_end) / 2.0
    ax.text(
        mid[0],
        mid[1],
        text,
        color="white",
        fontsize=8,
        ha="center",
        va="center",
        bbox=dict(boxstyle="round,pad=0.2", facecolor="black", alpha=0.6, edgecolor="none"),
    )
