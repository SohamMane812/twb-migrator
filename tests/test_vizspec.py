"""Phase 5: ChartSpec inference and bindings.

Expected values were read from the TWB XML / Phase 1-3 JSON (British Airways) and from the
hand-written SYNTHETIC sales workbook. No chart has been compared with a Tableau rendering, so
inferred kinds are asserted together with their evidence level, never as exact reproductions.
"""
from pathlib import Path

import pytest

from vizspec import ChartSpecDocument, build_chart_specs, parse_number_format

from .conftest import BA_TWB, QUERY_TWBS, ROOT, SYN_SALES, build_queries_for

AVG_METRIC = "avg_calculation_467529988195790848"
CNT_REVIEWS = "cnt_ba_reviews_csv_693b5ad7c0cc43c9ab5e245d8fb67e5f"


def _specs(path):
    wb, doc, layout, qdoc, sdoc, mapping, diags = build_queries_for(path)
    return wb, doc, qdoc, build_chart_specs(wb, qdoc, sdoc)


@pytest.fixture(scope="module")
def ba():
    wb, doc, qdoc, specs = _specs(BA_TWB)
    return {s.worksheet_name: s for s in specs.specs}


@pytest.fixture(scope="module")
def sales():
    wb, doc, qdoc, specs = _specs(SYN_SALES)
    return {s.worksheet_name: s for s in specs.specs}


# ---------------------------------------------------------------- British Airways
def test_ba_kinds_and_evidence_levels(ba):
    got = {n: (s.kind, s.inference.resolution, s.inference.confidence) for n, s in ba.items()}
    assert got == {"summary": ("kpi", "inferred", "high"), "Month": ("line", "inferred", "high"),
                   "Map": ("filled_map", "inferred", "medium"), "Aircraft": ("bar", "inferred", "high")}
    for s in ba.values():
        assert all(m.tableau_mark_class == "Automatic" for m in s.marks)
        assert s.inference.evidence and s.inference.rule.startswith("automatic_")


def test_ba_summary_kpi(ba):
    s = ba["summary"]
    assert s.layout == "kpi_row"
    assert [m.column for m in s.measures] == ["avg_rating", "avg_cabin_staff_service", "avg_entertainment",
                                              "avg_food_beverages", "avg_ground_service", "avg_seat_comfort",
                                              "avg_value_for_money"]
    assert all(m.format.decimals == 1 and m.format.thousands for m in s.measures)
    a = s.appearance
    assert (a.background_color, a.text_color, a.value_font_size_pt, a.value_bold, a.header_visible) == (
        "#013220", "#ffffff", 20.0, True, False)
    assert [seg.text for seg in s.title.segments] == ["summary"] and s.title.source.startswith("default")


def test_ba_month_line(ba):
    s = ba["Month"]
    assert (s.orientation, s.category.column, s.category.temporal, s.category.continuous) == (
        "vertical", "tmn_date", True, True)
    assert s.category.axis_title.visible is False
    (m,) = s.measures
    assert m.column == AVG_METRIC and m.color.mode == "fixed" and m.color.colors == ["#013220"]
    assert m.axis_title.visible is False
    assert (s.appearance.gridlines, s.appearance.axis_line, s.appearance.zero_line) == (False, False, False)
    segs = s.title.segments
    assert [x.text for x in segs] == ["Average ", None, " By Month"]
    assert (segs[1].parameter_id, segs[1].runtime_parameter, segs[1].default) == (
        "[Parameters].[Parameter 1]", "p_parameter_1", "Overall Rating")
    assert s.title.dynamic and s.title.style.bold and s.title.style.align == "center"


def test_ba_map(ba):
    s = ba["Map"]
    assert s.geo.column == "none_place" and s.geo.semantic_role == "[Country].[Name]"
    roles = {m.column: m.role for m in s.measures}
    assert roles == {AVG_METRIC: "color", CNT_REVIEWS: "tooltip"}
    color = next(m for m in s.measures if m.role == "color").color
    assert color.mode == "sequential" and len(color.colors) == 11 and color.colors[-1] == "#013220"
    cols = [seg.column for seg in s.tooltip if seg.column]
    assert cols == ["none_place", AVG_METRIC, CNT_REVIEWS]
    assert any(seg.text and "\n" in seg.text for seg in s.tooltip)
    assert any(d.code == "MAP_GEOMETRY_CLIENT_SIDE" for d in s.diagnostics)
    assert s.inference.caveats


def test_ba_aircraft_two_panels(ba):
    s = ba["Aircraft"]
    assert (s.orientation, s.layout, s.category.column) == ("horizontal", "facet_columns", "aircraft_group")
    avg, cnt = s.measures
    assert (avg.column, cnt.column) == (AVG_METRIC, CNT_REVIEWS)
    assert avg.color.colors[-1] == "#013220" and cnt.color.colors[-1] == "#e75480"
    assert avg.labels and cnt.labels and avg.format.decimals == 1
    assert avg.axis_title.segments[0].runtime_parameter == "p_parameter_1"  # datagraph binding
    assert [x.text for x in cnt.axis_title.segments] == ["Number of Reviews"]
    assert s.appearance.gridlines is False


# ---------------------------------------------------------------- synthetic
def test_synthetic_kinds(sales):
    got = {n: (s.kind, s.category.column if s.category else None) for n, s in sales.items()}
    assert got == {"ByRegion": ("bar", "none_region"), "ByMonth": ("line", "tmn_order_date"),
                   "Kpis": ("kpi", None), "ByZone": ("bar", "none_zone"), "ByGroup": ("bar", "product_group"),
                   "Ranked": ("unresolved", None)}
    assert [m.column for m in sales["Kpis"].measures] == ["sum_sales", "cnt_orders_csv_aaa111", "avg_quantity"]
    r = sales["Ranked"]
    assert r.inference.rule == "query_unsupported" and r.measures == [] and "RANK()" in r.inference.evidence[0]


# ---------------------------------------------------------------- generic invariants
@pytest.fixture(params=QUERY_TWBS, ids=lambda p: p.name, scope="module")
def case(request):
    return _specs(request.param)


def test_spec_columns_exist_in_query_results(case):
    wb, doc, qdoc, specs = case
    q = {x.query_id: x for x in qdoc.queries}
    for s in specs.specs:
        if s.kind == "unresolved":
            assert not s.measures and s.inference.resolution == "unresolved"
            continue
        cols = {c.name for c in q[s.query_id].output_schema}
        used = [m.column for m in s.measures] + ([s.category.column] if s.category else []) + s.table_columns
        assert set(used) <= cols, (s.worksheet_name, set(used) - cols)
        assert s.inference.evidence


def test_specs_round_trip_and_trace(case):
    wb, doc, qdoc, specs = case
    again = ChartSpecDocument.model_validate_json(specs.model_dump_json())
    assert again == specs
    for s in specs.specs:
        for ref in s.source_refs.values():
            (el,) = doc.resolve(ref.xpath)
            assert el.sourceline == ref.line


def test_number_format_parser():
    f = parse_number_format("n#,##0.0;-#,##0.0", "t")
    assert (f.decimals, f.thousands, f.percent) == (1, True, False)
    p = parse_number_format("p0.00%", "t")
    assert (p.decimals, p.percent) == (2, True)
    c = parse_number_format('c"$"#,##0', "t")
    assert (c.prefix, c.decimals, c.thousands) == ("$", 0, True)


FORBIDDEN = ["British Airways", "ba_reviews", "Countries.csv", "40195db4", "1pcnwoo1g4pvph10ksfk00hadk1e",
             "Calculation_467529988195790848", "Pick a metric", "Selected Metric", "Aircraft (group)",
             "22222222-0000", "11111111-0000", "SYNTHETIC_sales"]


def test_no_workbook_specific_values_in_engine_code():
    for pkg in ("vizspec", "backend", "compiler", "datasources"):
        for f in (ROOT / pkg).glob("*.py"):
            text = f.read_text(encoding="utf-8")
            hits = [w for w in FORBIDDEN if w in text]
            assert not hits, f"{f.relative_to(ROOT)} mentions {hits}"
