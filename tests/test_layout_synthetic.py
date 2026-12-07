"""Phase 2 behaviour on synthetic fixtures (layouts the BA workbook does not have).

All fixtures are hand-written and labeled SYNTHETIC; they test the engine's
rules, not Tableau's rendering.
"""
import pytest

from extractor.layout import build_layout

from .conftest import BA_TWB, SYN_EDGE, SYN_PIXELS, SYN_TILED, build_all


def _codes(diags):
    return {x.code for x in diags.diagnostics}


# --- tiled root + floating objects ------------------------------------------------
def test_tiled_root_and_floating_classification():
    _, _, layout, _, diags = build_all(SYN_TILED)
    d = layout.dashboards[0]
    assert d.components["1"].positioning.mode == "tiled"  # first top-level layout-basic
    assert {c: d.components[c].positioning.mode for c in ("11", "12", "13")} == dict.fromkeys(
        ("11", "12", "13"), "floating")
    checks = diags.summary["dashboards"]["Overview"]["checks"]
    assert checks["expected_overlaps"] == 3  # floating objects drawn over the tiled root
    assert checks["floating_overlaps"] == 1 and checks["unexpected_overlaps"] == 0
    ov = next(x for x in diags.diagnostics if x.code == "FLOATING_OVERLAP")
    assert ov.subject == "zone:12+zone:13" and ov.details["top"] == "13"


def test_all_component_types_supported():
    _, _, layout, _, _ = build_all(SYN_TILED)
    types = {c.component_type for c in layout.dashboards[0].components.values()}
    assert {"container", "visualization", "legend", "filter_control", "parameter_control", "image",
            "text", "web", "spacer"} <= types
    d = layout.dashboards[0]
    assert d.components["7"].content.legend_kind == "color" and d.components["7"].content.card_origin_sheet == "Bars"
    assert d.components["10"].content.image == {"image-file-url": "logo.png", "is-scaled": "true"}
    assert d.components["12"].content.url == "https://example.invalid/help"
    assert d.components["11"].dependencies.parameters == ["[Parameters].[Parameter 1]"]  # text placeholder


def test_nested_containers_tile_and_relative_geometry():
    _, _, layout, _, _ = build_all(SYN_TILED)
    d = layout.dashboards[0]
    for cid in ("2", "3", "6"):
        assert d.components[cid].container.tiling["exact"], cid
    assert d.components["2"].container.orientation == "horizontal"
    assert d.components["6"].constraints.is_fixed is True and d.components["6"].constraints.fixed_size == 246
    rel = d.components["5"].geometry.parent_relative_pixels
    assert (rel.x, rel.y, rel.w, rel.h) == (0, 392, 738, 392)
    assert d.components["5"].path == ["1", "2", "3"]


def test_box_model_per_side_overrides_shorthand():
    _, _, layout, _, _ = build_all(SYN_TILED)
    b = layout.dashboards[0].components["8"].box
    assert b.padding.model_dump() == {"top": 2.0, "right": 8.0, "bottom": 8.0, "left": 8.0}
    assert b.border.width.left == 3.0 and b.border.width.top is None  # unspecified stays None, not 0
    assert b.border.color == {"left": "#ff0000"} and b.border.style == {"left": "solid"}
    assert (b.halign, b.background_transparency) == ("center", "255")


# --- broken layouts: every diagnostic fires, nothing is guessed ------------------------
def test_edge_case_diagnostics():
    _, _, layout, _, diags = build_all(SYN_EDGE)
    assert {"UNEXPECTED_OVERLAP", "CONTAINER_TILING_OVERLAP", "CONTAINER_TILING_GAP",
            "CONTAINER_CROSS_AXIS_MISMATCH", "CHILD_OUTSIDE_PARENT", "MISSING_GEOMETRY",
            "UNSUPPORTED_COMPONENT", "HIDDEN_ZONE", "STYLE_VALUE_NOT_NUMERIC", "NEAR_ADJACENT_GAP",
            "DEVICE_LAYOUTS_NOT_NORMALIZED"} <= _codes(diags)
    d = layout.dashboards[0]
    missing = d.components["8"].geometry
    assert missing.raw is None and missing.pixels is None and missing.fraction is None
    assert d.components["9"].component_type == "unknown" and d.components["9"].geometry.pixels_snapped
    assert d.components["9"].box.unmapped_formats == {"padding": "wide"}
    assert d.device_layouts == ["Phone"]
    gap = next(x for x in diags.diagnostics if x.code == "NEAR_ADJACENT_GAP")
    assert gap.subject == "zone:1->zone:9" and gap.details["gap_px"] == 3.0
    tiling = d.components["4"].container.tiling
    assert tiling["gaps"] == [{"after": "5", "before": "6", "units": 5000.0}] and tiling["end_gap_units"] == 5000.0


# --- coordinate systems and sizing modes ----------------------------------------
def test_pixel_coordinates_with_automatic_sizing():
    _, _, layout, _, diags = build_all(SYN_PIXELS)
    d = layout.dashboards[0]
    assert d.coordinate_system.units == "pixels" and d.coordinate_system.scale is None
    assert d.sizing.mode == "automatic" and d.sizing.reference_canvas is None
    assert "NO_REFERENCE_CANVAS" in _codes(diags)
    g = d.components["3"].geometry
    assert (g.pixels.w, g.pixels.h) == (500, 600) and g.fraction is None  # no canvas -> no fraction invented


def test_user_supplied_canvas():
    _, _, layout, _, diags = build_all(SYN_PIXELS, canvas="800x600")
    d = layout.dashboards[0]
    assert d.sizing.reference_source == "user-supplied"
    f = d.components["3"].geometry.fraction
    assert (f.w, f.h) == (0.625, 1.0)
    assert "CANVAS_USER_SUPPLIED" in _codes(diags)


def test_canvas_override_differing_from_fixed_size_is_flagged():
    _, _, layout, _, diags = build_all(BA_TWB, canvas="1600x900")
    assert "CANVAS_OVERRIDE_DIFFERS" in _codes(diags)
    assert layout.dashboards[0].components["3"].geometry.pixels_snapped.x == 293  # 18333*1600/1e5


def test_range_sizing_has_no_canvas(tmp_path):
    src = SYN_TILED.read_text(encoding="utf-8").replace(
        "<size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' sizing-mode='fixed'/>",
        "<size maxheight='900' maxwidth='1200' minheight='600' minwidth='800' sizing-mode='range'/>")
    p = tmp_path / "SYNTHETIC_range.twb"
    p.write_text(src, encoding="utf-8")
    _, _, layout, _, diags = build_all(p)
    d = layout.dashboards[0]
    assert d.sizing.mode == "range" and d.sizing.reference_canvas is None
    assert (d.sizing.min_width, d.sizing.max_width) == (800, 1200)
    assert all(c.geometry.pixels is None and c.geometry.fraction is not None for c in d.components.values())
    assert "NO_REFERENCE_CANVAS" in _codes(diags)


def test_bad_canvas_argument_is_rejected():
    from extractor import build_workbook, load_twb
    with pytest.raises(ValueError):
        build_layout(load_twb(SYN_TILED), build_workbook(SYN_TILED), "wide")
