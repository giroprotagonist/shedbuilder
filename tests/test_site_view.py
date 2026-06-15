"""Tests for site plan overlay module."""

import numpy as np
import pytest
from PIL import Image

from config import ShedConfig
from presets import apply_preset
from site_view import (
    SitePlacement,
    auto_placement_defaults,
    compute_footprint_polygon,
    render_site_view,
)


@pytest.fixture
def portland_config() -> ShedConfig:
    return apply_preset("Portland 16×12 Lean-To DIY")


def _blank_image_bytes(width: int = 800, height: int = 600) -> bytes:
    img = Image.new("RGB", (width, height), color=(120, 140, 100))
    from io import BytesIO

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_site_view_imports_and_renders(portland_config):
    fig = render_site_view(portland_config, _blank_image_bytes())
    assert fig is not None
    import matplotlib.pyplot as plt

    plt.close(fig)


def test_footprint_polygon_four_points_correct_aspect_ratio(portland_config):
    placement = SitePlacement(feet_per_pixel=0.05)
    poly = compute_footprint_polygon(portland_config, placement)
    assert poly.shape == (4, 2)

    edge_a = np.linalg.norm(poly[1] - poly[0])
    edge_b = np.linalg.norm(poly[2] - poly[1])
    expected_ratio = portland_config.width_ft / portland_config.length_ft
    actual_ratio = edge_a / edge_b
    assert actual_ratio == pytest.approx(expected_ratio, rel=0.01)


def test_auto_placement_defaults_within_image():
    placement = auto_placement_defaults(1200, 900)
    assert 0 <= placement.corner_x <= 1200
    assert 0 <= placement.corner_y <= 900
    assert 0.01 <= placement.feet_per_pixel <= 0.2
