"""Phase 1 acceptance tests for the British Airways Reviews.twb fixture.

Every expected value here was read directly from the TWB XML (see the audit
notes in output/british_airways_reviews/). These tests pin the workbook's
facts; workbook-agnostic behaviour lives in test_invariants.py.
"""
import json
from collections import Counter

import pytest

from extractor.audit import audit_inventory

from .conftest import BA_INVENTORY

DS = "federated.1pcnwoo1g4pvph10ksfk00hadk1e"


def _sheet(wb, name):
    return next(w for w in wb.worksheets if w.name == name)


def _flags(wb, code):
    return [f for f in wb.flags if f.code == code]


# --- Brief acceptance: 1 dashboard / 4 worksheets / 13 zones / 3 actions ----------
def test_brief_counts(ba_wb):
    c = ba_wb.counts
    assert (c["dashboards"], c["worksheets"], c["dashboard_zones"], c["actions"]) == (1, 4, 13, 3)


def test_dashboard_size(ba_dash):
    assert ba_dash.name == "Dashboard 1"
    assert (ba_dash.size.sizing_mode, ba_dash.size.width_px, ba_dash.size.height_px) == ("fixed", 1200, 700)


def test_zone_roles(ba_dash):
    roles = Counter(z.role for z in ba_dash.zones.values())
    assert roles == {"visualization": 4, "filter_control": 5, "parameter_control": 1,
                     "container": 1, "text": 1, "spacer": 1}
    cards = {z.worksheet for z in ba_dash.zones.values() if z.category == "card"}
    assert cards == {"summary", "Month", "Map", "Aircraft"}
    # containers, controls and spacers are never cards
    assert all(z.category != "card" for z in ba_dash.zones.values() if z.role != "visualization")


def test_zone_tree_structure(ba_dash):
    z = ba_dash.zones
    assert ba_dash.root_zone_ids == ["1", "2", "3", "4", "10", "11", "12"]
    assert z["10"].container_orientation == "vertical"
    assert z["10"].children == ["9", "5", "7", "6", "8", "13"]  # document order = sidebar order
    assert all(z[c].parent_id == "10" for c in z["10"].children)
    assert z["1"].text.text.strip() == "British Airways Reviews"
    assert z["2"].show_title is False


def test_raw_geometry_is_verbatim(ba_dash, ba_doc):
    for z in ba_dash.zones.values():
        el = ba_doc.resolve(z.source.xpath)[0]
        assert (z.layout.raw.x, z.layout.raw.y, z.layout.raw.w, z.layout.raw.h) == \
            tuple(float(el.get(k)) for k in "xywh")


def test_zone_styles_captured(ba_dash):
    z = ba_dash.zones
    assert z["1"].style["background-color"] == "#013220"
    assert z["12"].style["background-color"] == "#013220"
    assert all(z[c].style.get("margin") == "4" for c in z["10"].children)
    run = z["1"].text.runs[0].attributes
    assert run == {"bold": "true", "fontalignment": "1", "fontcolor": "#ffffff", "fontsize": "18"}


# --- Controls: 5 filters + 1 parameter, bound to datasource-scoped filters ------
def test_controls_link_to_shared_filters(ba_wb, ba_dash):
    filters = [z for z in ba_dash.zones.values() if z.role == "filter_control"]
    assert {z.control_field.instance for z in filters} == {
        "tmn:date:qk", "none:seat_type:nk", "none:traveller_type:nk", "Aircraft (group)", "none:Continent:nk"}
    assert all(z.linked_filter_scope == "datasource" for z in filters)
    assert all(z.control_sheet == "Map" for z in filters)  # card origin, not scope
    assert {z.control_mode for z in filters} == {None, "radiolist", "dropdown"}
    param = next(z for z in ba_dash.zones.values() if z.role == "parameter_control")
    assert param.linked_parameter_id == "[Parameters].[Parameter 1]" and param.control_mode == "list"
    assert not _flags(ba_wb, "CONTROL_UNLINKED")


def test_shared_filter_state(ba_wb):
    sf = {f.field.instance: f for f in ba_wb.shared_filters}
    assert len(sf) == 5 and all(f.scope == "datasource" and f.owner == DS for f in sf.values())
    assert sf["tmn:date:qk"].range == {"min": "#2016-03-01 00:00:00#", "max": "#2023-10-01 00:00:00#",
                                       "included_values": "in-range"}
    for k in ("none:seat_type:nk", "none:traveller_type:nk", "Aircraft (group)", "none:Continent:nk"):
        assert sf[k].enumeration == "all" and sf[k].members == []
    # every worksheet slices on all five shared-filter fields
    for w in ba_wb.worksheets:
        assert set(sf) <= {s.instance for s in w.slices}, w.name


# --- Datasources -------------------------------------------------------------
def test_physical_tables(ba_wb):
    ds = next(d for d in ba_wb.datasources if d.datasource_id == DS)
    assert ds.caption == "ba_reviews+" and not ds.has_custom_sql
    t = {t.name: t for t in ds.tables}
    assert list(t) == ["ba_reviews.csv", "Countries.csv"]
    assert len(t["ba_reviews.csv"].columns) == 19 and len(t["Countries.csv"].columns) == 4
    assert [c.name for c in t["Countries.csv"].columns] == ["Country", "Code", "Continent", "Region"]
    assert all(x.data_availability == "not_embedded" for x in t.values())
    assert t["Countries.csv"].declared_location == "D:/Projects/British Airways Review Dashboard/Countries.csv"
    assert all(x.text_format["locale"] == "en_GB" for x in t.values())


def test_relationship_is_logical_and_unvalidated(ba_wb):
    ds = next(d for d in ba_wb.datasources if d.datasource_id == DS)
    (r,) = ds.relationships
    assert (r.kind, r.operator, r.left_field, r.right_field) == ("logical", "=", "[place]", "[Country]")
    assert (r.left_table, r.right_table) == ("ba_reviews.csv", "Countries.csv")
    assert r.validation_status == "needs_data"
    assert _flags(ba_wb, "SEMANTIC_ROLE_MISMATCH")


def test_extract_recorded_but_unavailable(ba_wb):
    ds = next(d for d in ba_wb.datasources if d.datasource_id == DS)
    assert ds.extract.enabled and ds.extract.connection_class == "hyper" and not ds.extract.available
    assert ds.extract.update_time == "02/28/2025 07:16:55 PM"
    hints = {f.name: f.profiling_hints for f in ds.fields if f.profiling_hints}
    assert hints["[place]"]["approx_distinct_count"] == 50
    assert hints["[Country]"]["approx_distinct_count"] == 251
    assert len(hints) == 23


# --- Parameter and calculations ---------------------------------------------
def test_parameter(ba_wb):
    (p,) = ba_wb.parameters
    assert (p.caption, p.current_value, p.domain_type) == ("Pick a metric", "Overall Rating", "list")
    assert [m.value for m in p.members] == ["Overall Rating", "Cabin Staff Service", "Entertainment", "Food",
                                            "Ground Service", "Seat Comfort", "Value"]
    assert p.used_by_calculations == [f"[{DS}].[Calculation_467529988195790848]"]
    # parameter is modelled once, not also as a calculation
    params_ds = next(d for d in ba_wb.datasources if d.is_parameters)
    assert params_ds.calculations == []


def test_selected_metric_kept_raw(ba_wb):
    calc = next(c for d in ba_wb.datasources for c in d.calculations if c.caption == "Selected Metric")
    assert calc.field == "[Calculation_467529988195790848]" and calc.parse_status == "not_parsed"
    assert calc.references_parameters == ["[Parameters].[Parameter 1]"]
    assert calc.referenced_fields == ["[Parameters].[Parameter 1]", "[rating]", "[cabin_staff_service]",
                                      "[entertainment]", "[food_beverages]", "[ground_service]",
                                      "[seat_comfort]", "[value_for_money]"]


def test_aircraft_group_members_exact(ba_wb, ba_doc):
    calc = next(c for d in ba_wb.datasources for c in d.calculations if c.field == "[Aircraft (group)]")
    (b,) = calc.bins
    assert b.value == "Various" and len(b.members) == 140 and len(set(b.members)) == 140
    xml_members = [v.text for v in ba_doc.resolve(calc.source.xpath + "/calculation/bin/value")]
    assert b.members_raw == xml_members  # exact code points, document order
    assert "Boeing\u00a0777" in b.members and "Boeing 777" not in b.members  # NO-BREAK SPACE, verbatim
    assert {"A320neo", "A320Neo", "A320NEO"} <= set(b.members)
    assert len({m.casefold() for m in b.members}) == 134
    assert _flags(ba_wb, "BIN_CASE_VARIANTS") and _flags(ba_wb, "UNUSUAL_WHITESPACE")


# --- Worksheets ----------------------------------------------------------------
def test_worksheet_shelves_and_panes(ba_wb):
    ac = _sheet(ba_wb, "Aircraft")
    assert [f.instance for f in ac.rows.fields] == ["Aircraft (group)"]
    assert [f.instance for f in ac.cols.fields] == [
        "avg:Calculation_467529988195790848:qk", "cnt:ba_reviews.csv_693B5AD7C0CC43C9AB5E245D8FB67E5F:qk"]
    assert ac.cols.operators == ["+"]
    assert len(ac.panes) == 3  # default pane + one per measure; both measures preserved
    assert [p.x_axis_field.instance if p.x_axis_field else None for p in ac.panes] == [
        None, "avg:Calculation_467529988195790848:qk", "cnt:ba_reviews.csv_693B5AD7C0CC43C9AB5E245D8FB67E5F:qk"]
    (s,) = ac.sorts
    assert (s.kind, s.direction, s.by_field.instance) == ("shelf-sort-v2", "DESC",
                                                         "avg:Calculation_467529988195790848:qk")

    mo = _sheet(ba_wb, "Month")
    assert [f.instance for f in mo.cols.fields] == ["tmn:date:qk"]
    assert [f.instance for f in mo.rows.fields] == ["avg:Calculation_467529988195790848:qk"]

    mp = _sheet(ba_wb, "Map")
    assert {f.special for f in (*mp.rows.fields, *mp.cols.fields)} == {"generated_geo"}
    assert [e.channel for e in mp.panes[0].encodings] == ["color", "lod", "tooltip", "geometry"]
    assert "Number of Reviews" in mp.panes[0].tooltip.text

    su = _sheet(ba_wb, "summary")
    assert su.rows.raw == "" and su.cols.fields[0].special == "measure_names"
    (ms,) = su.sorts
    assert ms.kind == "manual-sort" and ms.order[0] == f'"[{DS}].[avg:rating:qk]"'
    mn = next(f for f in su.filters if f.kind == "measure_names")
    assert len(mn.members) == 7
    assert all(not p.mark_resolved for w in ba_wb.worksheets for p in w.panes)  # all 'Automatic'


def test_dynamic_titles_and_axis_binding(ba_wb):
    for name in ("Aircraft", "Map", "Month"):
        assert [r.raw for r in _sheet(ba_wb, name).title.field_refs] == ["[Parameters].[Parameter 1]"]
    assert _sheet(ba_wb, "summary").title is None
    (b,) = ba_wb.dynamic_bindings
    assert (b.kind, b.worksheet, b.bound_to.raw) == ("axis_title", "Aircraft", "[Parameters].[Parameter 1]")
    assert b.target_field.instance == "avg:Calculation_467529988195790848:qk"
    assert not _flags(ba_wb, "STATIC_AXIS_TITLE")


# --- Actions -----------------------------------------------------------------
def test_actions_and_effective_targets(ba_wb):
    a = {x.source_worksheet: x for x in ba_wb.actions}
    assert set(a) == {"Month", "Map", "Aircraft"}
    for src, level in (("Month", "[tmn:date:ok]"), ("Map", "[place]"), ("Aircraft", "[Aircraft (group)]")):
        act = a[src]
        assert (act.behavior, act.activation, act.auto_clear) == ("filter", "on-select", True)
        assert (act.target_dashboard, act.field_mapping) == ("Dashboard 1", "all")
        targets = {t.worksheet for t in act.effective_targets}
        assert targets == {"summary", "Month", "Map", "Aircraft"} - {src}  # never filters its own sheet
        assert {t.level for t in act.effective_targets} == {level}


# --- Blockers are surfaced, nothing fabricated ---------------------------------------
def test_blockers_flagged(ba_wb):
    assert {f.subject for f in _flags(ba_wb, "DATA_NOT_EMBEDDED")} == {"table:ba_reviews.csv",
                                                                       "table:Countries.csv"}
    assert all(f.severity == "blocker" for f in _flags(ba_wb, "DATA_NOT_EMBEDDED"))
    assert _flags(ba_wb, "GENERATED_GEOGRAPHY")[0].subject == "worksheet:Map"
    assert _flags(ba_wb, "EXTRACT_NOT_AVAILABLE")
    assert ba_wb.unsupported == []


def test_inventory_audit_has_no_mismatches(ba_wb, ba_doc):
    report = audit_inventory(json.loads(BA_INVENTORY.read_text(encoding="utf-8")), ba_wb, ba_doc)
    mismatches = [f for f in report["findings"] if f["status"] == "mismatch"]
    assert mismatches == [], mismatches
    gap_subjects = {f["subject"] for f in report["findings"] if f["status"] == "gap"}
    assert "shared-view filters" in gap_subjects and "Aircraft axis_title" in gap_subjects
