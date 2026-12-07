"""Phase 2 acceptance tests for British Airways Reviews.twb.

Expected pixel values were computed by hand from the raw XML (raw * 1200 or
700 / 100000, edges rounded half-up), not copied from program output.
"""
import pytest

from .conftest import BA_TWB, build_all

VIS = {"2": "summary", "3": "Month", "4": "Map", "11": "Aircraft"}
SIDEBAR = ["9", "5", "7", "6", "8", "13"]

# zone id -> snapped pixel box (x, y, w, h) on the 1200x700 canvas
EXPECTED_PX = {
    "1": (0, 0, 200, 100), "2": (200, 0, 999, 100), "3": (220, 110, 444, 280), "4": (675, 110, 517, 280),
    "10": (0, 102, 200, 595), "9": (0, 102, 200, 133), "5": (0, 235, 200, 73), "7": (0, 308, 200, 134),
    "6": (0, 442, 200, 133), "8": (0, 575, 200, 61), "13": (0, 636, 200, 61), "11": (220, 395, 971, 300),
    "12": (200, 100, 3, 600),
}


@pytest.fixture(scope="module")
def ba():
    wb, doc, layout, tree, diags = build_all(BA_TWB)
    return wb, layout.dashboards[0], tree.dashboards[0], diags


def _codes(diags):
    return [x.code for x in diags.diagnostics]


def test_all_13_zones_present(ba):
    _, d, _, _ = ba
    assert len(d.components) == 13
    assert d.root_ids == ["1", "2", "3", "4", "10", "11", "12"]


def test_four_visualizations_reference_their_worksheets(ba):
    wb, d, _, _ = ba
    vis = {c.component_id: c.content.worksheet for c in d.components.values() if c.component_type == "visualization"}
    assert vis == VIS
    assert set(vis.values()) == {w.name for w in wb.worksheets}
    assert d.components["2"].content.show_title is False


def test_component_types(ba):
    _, d, _, _ = ba
    t = {c.component_id: c.component_type for c in d.components.values()}
    assert t["1"] == "text" and t["10"] == "container" and t["12"] == "spacer" and t["9"] == "parameter_control"
    assert [t[i] for i in ["5", "7", "6", "8", "13"]] == ["filter_control"] * 5


def test_sidebar_controls_stay_in_their_container(ba):
    _, d, tree, _ = ba
    c = d.components["10"]
    assert c.children == SIDEBAR and c.container.orientation == "vertical"
    assert all(d.components[k].parent_id == "10" and d.components[k].positioning.mode == "tiled" for k in SIDEBAR)
    t = c.container.tiling
    assert t["exact"] and t["order_matches_document"] and not t["gaps"] and not t["overlaps"]
    node = next(n for n in tree.roots if n.id == "10")
    assert [n.id for n in node.children] == SIDEBAR
    labels = [d.components[k].label for k in SIDEBAR]
    assert labels == ["Pick a metric", "Month-Trunc(Date)", "Seat Type", "Traveller Type",
                      "Aircraft (group)", "Continent"]


def test_positioning(ba):
    _, d, _, diags = ba
    for rid in d.root_ids:
        p = d.components[rid].positioning
        assert (p.mode, p.evidence_level) == ("floating", "inferred")
    assert "POSITIONING_INFERRED" in _codes(diags)


def test_sizing_and_coordinate_system(ba):
    _, d, _, _ = ba
    s, cs = d.sizing, d.coordinate_system
    assert (s.mode, s.reference_canvas.width, s.reference_canvas.height, s.reference_source) == \
        ("fixed", 1200, 700, "fixed-size")
    assert (cs.units, cs.scale, cs.max_right, cs.max_bottom) == ("normalized", 100000, 99917, 100000)
    assert cs.pixel_grid_max_residual <= 0.01  # authored floating zones sit on whole pixels


def test_snapped_pixels_match_hand_calculation(ba):
    _, d, _, _ = ba
    got = {cid: tuple(int(v) for v in (c.geometry.pixels_snapped.x, c.geometry.pixels_snapped.y,
                                       c.geometry.pixels_snapped.w, c.geometry.pixels_snapped.h))
           for cid, c in d.components.items()}
    assert got == EXPECTED_PX
    # tiled children share edges exactly after snapping: no 1px gaps or overlaps
    ys = [(d.components[k].geometry.pixels_snapped.y, d.components[k].geometry.pixels_snapped.h) for k in SIDEBAR]
    for (y0, h0), (y1, _) in zip(ys, ys[1:]):
        assert y0 + h0 == y1
    assert ys[0][0] == 102 and ys[-1][0] + ys[-1][1] == 697


def test_sidebar_offset_is_container_geometry_not_padding(ba):
    _, d, _, diags = ba
    gap = next(x for x in diags.diagnostics if x.code == "NEAR_ADJACENT_GAP" and x.subject == "zone:1->zone:10")
    assert gap.details["gap_units"] == 285 and gap.details["gap_px"] == pytest.approx(1.995)
    cause = gap.details["cause"]["10"]
    assert cause["container_padding"] is None and cause["container_margin"] is None
    assert cause["children_tile_exactly"] is True and cause["conclusion"].startswith("container's own stored")
    bottom = next(x for x in diags.diagnostics if x.code == "CANVAS_EDGE_GAP" and x.subject == "zone:10")
    assert bottom.details["gap_units"] == 429 and bottom.details["gap_px"] == pytest.approx(3.003)
    # the children's margin=4 is an inset inside each child, not an offset of the container
    assert all(d.components[k].box.margin.top == 4 for k in SIDEBAR)
    assert d.components["10"].box.raw_formats == {}


def test_no_unexpected_overlaps(ba):
    _, _, _, diags = ba
    checks = diags.summary["dashboards"]["Dashboard 1"]["checks"]
    assert checks["unexpected_overlaps"] == 0 and checks["floating_overlaps"] == 0
    assert checks["child_outside_parent"] == 0
    assert not [x for x in diags.diagnostics if x.severity == "error"]


def test_box_model_and_text(ba):
    _, d, _, _ = ba
    title = d.components["1"]
    assert title.box.background_color == "#013220" and title.box.border.style["top"] == "none"
    assert title.content.text.text.strip() == "British Airways Reviews"
    assert title.content.text.runs[0].attributes["fontsize"] == "18"
    assert d.components["12"].box.background_color == "#013220"


def test_dependencies_link_controls_to_cards(ba):
    _, d, _, _ = ba
    assert d.components["9"].dependencies.affects_components == ["3", "4", "11"]  # summary ignores the parameter
    for fid in ["5", "7", "6", "8", "13"]:
        assert d.components[fid].dependencies.affects_components == ["2", "3", "4", "11"]
        assert d.components[fid].content.filter_scope == "datasource"
    assert d.components["2"].dependencies.parameters == []
    assert d.components["3"].dependencies.action_sources == ["[Action1_D25CC4D590C54A01B6CDE1855BCAB3EB]"]
    assert len(d.components["3"].dependencies.action_targets) == 2
