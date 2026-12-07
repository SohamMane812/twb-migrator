"""Phase 2 workbook-agnostic layout invariants.

Run against the real British Airways TWB and every synthetic fixture, so no
rule here may depend on a particular workbook.
"""
import json

import jsonschema
import pytest

from extractor.export_schemas import SCHEMAS, render
from extractor.layout import LAYOUT_FILES, NORMALIZED_SCALE, write_layout_outputs
from extractor.layout_schema import LayoutDiagnostics, LayoutDocument, LayoutTree

from .conftest import LAYOUT_TWBS, SCHEMA_DIR, build_all

CHART_KEYS = {"panes", "rows", "cols", "encodings", "mark_class", "shelf", "sorts", "slices"}


@pytest.fixture(params=LAYOUT_TWBS, ids=lambda p: p.name, scope="module")
def case(request):
    return build_all(request.param)


def _walk_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _walk_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_keys(v)


def test_every_zone_becomes_one_component(case):
    wb, doc, layout, _, _ = case
    for d, ld in zip(wb.dashboards, layout.dashboards):
        xml_ids = [z.get("id") for z in doc.resolve(d.source.xpath + "/zones//zone")]
        assert sorted(ld.components) == sorted(xml_ids)
        assert sorted(ld.component_order) == sorted(xml_ids)
        assert [ld.components[c].render_order for c in ld.component_order] == list(range(len(xml_ids)))


def test_hierarchy_is_consistent(case):
    _, _, layout, tree, _ = case
    for d, td in zip(layout.dashboards, tree.dashboards):
        comps = d.components
        for c in comps.values():
            for k in c.children:
                assert comps[k].parent_id == c.component_id and comps[k].depth == c.depth + 1
            if c.parent_id:
                assert c.component_id in comps[c.parent_id].children
                assert c.path == comps[c.parent_id].path + [c.parent_id]
                assert c.positioning.mode == "tiled" and c.positioning.evidence_level == "structural"
            else:
                assert c.path == [] and c.component_id in d.root_ids
            if c.component_type == "container":
                assert c.container and c.container.child_ids == c.children

        # layout_tree.json carries exactly the same hierarchy
        def flatten(nodes, parent=None):
            for n in nodes:
                yield n.id, parent, [k.id for k in n.children]
                yield from flatten(n.children, n.id)
        assert {i: (p, ch) for i, p, ch in flatten(td.roots)} == \
            {c.component_id: (c.parent_id, c.children) for c in comps.values()}


def test_raw_geometry_is_verbatim_and_fractions_consistent(case):
    _, doc, layout, _, _ = case
    for d in layout.dashboards:
        cs, cv = d.coordinate_system, d.sizing.reference_canvas
        for c in d.components.values():
            el = doc.resolve(c.source.xpath)[0]
            g = c.geometry
            if any(el.get(k) is None for k in "xywh"):
                assert g.raw is None and g.fraction is None and g.pixels is None
                continue
            assert (g.raw.x, g.raw.y, g.raw.w, g.raw.h) == tuple(float(el.get(k)) for k in "xywh")
            if cs.units == "normalized":
                for k in "xywh":
                    assert getattr(g.fraction, k) == pytest.approx(getattr(g.raw, k) / NORMALIZED_SCALE, abs=1e-6)
            else:
                assert g.pixels == g.raw
                assert (g.fraction is None) == (cv is None)


def test_pixels_consistent_with_fractions_and_snapping(case):
    _, _, layout, _, _ = case
    for d in layout.dashboards:
        cv = d.sizing.reference_canvas
        for c in d.components.values():
            g = c.geometry
            if g.pixels is None:
                assert g.pixels_snapped is None
                continue
            if g.fraction is not None and cv is not None:
                assert g.pixels.x == pytest.approx(g.fraction.x * cv.width, abs=1e-3)
                assert g.pixels.w == pytest.approx(g.fraction.w * cv.width, abs=1e-3)
                assert g.pixels.y == pytest.approx(g.fraction.y * cv.height, abs=1e-3)
                assert g.pixels.h == pytest.approx(g.fraction.h * cv.height, abs=1e-3)
            p, s = g.pixels, g.pixels_snapped
            for exact, snapped in ((p.x, s.x), (p.y, s.y), (p.x + p.w, s.x + s.w), (p.y + p.h, s.y + s.h)):
                assert abs(exact - snapped) <= 0.5 and snapped == int(snapped)


def test_parent_relative_geometry(case):
    _, _, layout, _, _ = case
    for d in layout.dashboards:
        for c in d.components.values():
            p = d.components.get(c.parent_id) if c.parent_id else None
            if p is None or p.geometry.raw is None or c.geometry.raw is None:
                assert c.geometry.parent_relative_fraction is None
                continue
            r, pr, rel = c.geometry.raw, p.geometry.raw, c.geometry.parent_relative_fraction
            # fractions are stored to 6 decimals: max error is 0.5e-6 of the parent's extent
            tx, ty = pr.w * 0.5e-6 + 1e-9, pr.h * 0.5e-6 + 1e-9
            assert pr.x + rel.x * pr.w == pytest.approx(r.x, abs=tx)
            assert pr.y + rel.y * pr.h == pytest.approx(r.y, abs=ty)
            assert rel.w * pr.w == pytest.approx(r.w, abs=tx)
            assert rel.h * pr.h == pytest.approx(r.h, abs=ty)
            if c.geometry.parent_relative_pixels:
                ps, cs = p.geometry.pixels_snapped, c.geometry.pixels_snapped
                assert (ps.x + c.geometry.parent_relative_pixels.x, ps.y + c.geometry.parent_relative_pixels.y) \
                    == (cs.x, cs.y)


def test_no_pixels_invented_without_canvas(case):
    _, _, layout, _, diags = case
    for d in layout.dashboards:
        if d.sizing.reference_canvas is None:
            assert any(x.code == "NO_REFERENCE_CANVAS" and x.dashboard == d.name for x in diags.diagnostics)
            if d.coordinate_system.units == "normalized":
                assert all(c.geometry.pixels is None for c in d.components.values())
            else:
                assert all(c.geometry.fraction is None for c in d.components.values())


def test_layout_is_separate_from_chart_configuration(case):
    _, _, layout, _, _ = case
    keys = set(_walk_keys(layout.model_dump(mode="json")))
    assert not (keys & CHART_KEYS), keys & CHART_KEYS
    for c in (c for d in layout.dashboards for c in d.components.values()):
        if c.component_type == "visualization":
            assert c.content.worksheet  # a reference, resolved against worksheets.json


def test_source_refs_resolve(case):
    _, doc, layout, tree, diags = case

    def refs(o):
        if isinstance(o, dict):
            if set(o) == {"xpath", "line"}:
                yield o
            for v in o.values():
                yield from refs(v)
        elif isinstance(o, list):
            for v in o:
                yield from refs(v)

    for model in (layout, diags):
        for r in refs(model.model_dump(mode="json")):
            els = doc.resolve(r["xpath"])
            assert len(els) == 1 and els[0].sourceline == r["line"], r

    def nodes(ns):
        for n in ns:
            yield n
            yield from nodes(n.children)
    for d in tree.dashboards:
        for n in nodes(d.roots):
            (el,) = doc.resolve(n.source_xpath)
            assert el.get("id") == n.id


def test_diagnostics_subjects_reference_real_zones(case):
    _, _, layout, _, diags = case
    ids = {(d.name, c) for d in layout.dashboards for c in d.components}
    for x in diags.diagnostics:
        for part in x.subject.replace("->", "+").split("+"):
            if part.startswith("zone:"):
                assert (x.dashboard, part[5:]) in ids, x


def test_outputs_validate_against_json_schema(case, tmp_path):
    _, _, layout, tree, diags = case
    write_layout_outputs(layout, tree, diags, tmp_path)
    for out_name, schema_name in zip(LAYOUT_FILES, SCHEMAS):
        schema = json.loads((SCHEMA_DIR / schema_name).read_text(encoding="utf-8"))
        data = json.loads((tmp_path / out_name).read_text(encoding="utf-8"))
        jsonschema.validate(data, schema)
    # and round-trip through the Pydantic models
    assert LayoutDocument.model_validate_json((tmp_path / LAYOUT_FILES[0]).read_text(encoding="utf-8")) == layout
    assert LayoutTree.model_validate_json((tmp_path / LAYOUT_FILES[1]).read_text(encoding="utf-8")) == tree
    assert LayoutDiagnostics.model_validate_json((tmp_path / LAYOUT_FILES[2]).read_text(encoding="utf-8")) == diags


def test_layout_output_is_deterministic(case, tmp_path):
    wb, doc, layout, tree, diags = case
    h1 = write_layout_outputs(layout, tree, diags, tmp_path / "a")
    again = build_all(doc.path)
    h2 = write_layout_outputs(*again[2:], tmp_path / "b")
    assert h1 == h2


def test_build_layout_does_not_mutate_phase1_ir(case):
    wb, doc, _, _, _ = case
    from extractor import build_workbook
    from extractor.layout import build_layout
    fresh = build_workbook(doc.path)
    before = fresh.model_dump(mode="json")
    build_layout(doc, fresh)
    assert fresh.model_dump(mode="json") == before == wb.model_dump(mode="json")


def test_committed_json_schemas_are_current():
    rendered = render()
    for name, text in rendered.items():
        assert (SCHEMA_DIR / name).read_text(encoding="utf-8") == text, \
            f"{name} is stale: run  python -m extractor.export_schemas"
