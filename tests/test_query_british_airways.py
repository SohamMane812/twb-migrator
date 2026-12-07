"""Phase 3 on the real British Airways workbook.

No CSV data exists, so nothing here executes against data: the strongest claim
is that each query binds in DuckDB against empty tables built from the declared
schema. Expected structures were read from the TWB XML.
"""
import pytest

from compiler.bindings import BindingError, bind
from compiler.validation import schema_bind

from .conftest import BA_TWB, build_queries_for

DS = "federated.1pcnwoo1g4pvph10ksfk00hadk1e"
UUIDS = {"Aircraft": "4d2a6ba2-e834-45a0-8080-f4c1278774db", "Map": "976f03f5-0fda-49a7-a543-650ff12c96dd",
         "Month": "3163908f-5561-470f-bb06-17ca21e3adb6", "summary": "f6f09e71-320d-4b2a-9b38-55aa50da48bb"}
SHARED = {"tmn:date:qk", "none:seat_type:nk", "none:traveller_type:nk", "Aircraft (group)", "none:Continent:nk"}
ACTIONS = {"Month": "[Action1_D25CC4D590C54A01B6CDE1855BCAB3EB]", "Map": "[Action2_60AF29553D0E48678329F444BEA25D5C]",
           "Aircraft": "[Action3_809D254237F0479284DABC1762A343DB]"}


@pytest.fixture(scope="module")
def ba():
    wb, doc, layout, qdoc, sdoc, mapping, diags = build_queries_for(BA_TWB)
    q = {x.worksheet_name: x for x in qdoc.queries}
    s = {x.query_id: x for x in sdoc.queries}
    return wb, q, s, sdoc, mapping, diags


def test_one_query_per_worksheet_with_stable_ids(ba):
    _, q, _, _, _, _ = ba
    assert set(q) == set(UUIDS)
    for name, uuid in UUIDS.items():
        assert q[name].worksheet_id == uuid and q[name].query_id == f"q_{uuid}"
        assert q[name].datasource_id == DS and q[name].base_table == "ba_reviews_csv"


def test_card_mapping(ba):
    _, q, _, _, mapping, _ = ba
    (d,) = mapping.dashboards
    assert d.dashboard_id == "40195db4-6c77-4599-a9a3-3b8978f0c9dd"
    cards = {c.component_id: (c.worksheet, c.query_id) for c in d.cards}
    assert cards == {"2": ("summary", q["summary"].query_id), "3": ("Month", q["Month"].query_id),
                     "4": ("Map", q["Map"].query_id), "11": ("Aircraft", q["Aircraft"].query_id)}
    ctl = {c.component_id: c for c in d.controls}
    assert ctl["9"].runtime_parameters == ["p_parameter_1"]
    assert set(ctl["9"].affects_query_ids) == {q[n].query_id for n in ("Month", "Map", "Aircraft")}
    for zid in ("5", "7", "6", "8", "13"):
        assert len(ctl[zid].affects_query_ids) == 4
    act = {a.source_worksheet: a for a in d.actions}
    for src in ACTIONS:
        assert set(act[src].target_query_ids) == {q[n].query_id for n in UUIDS if n != src}
        assert act[src].auto_clear is True
    assert mapping.worksheets_without_cards == []


def test_summary_measures(ba):
    _, q, s, _, _, _ = ba
    x = q["summary"]
    assert x.dimensions == []
    assert [m.aggregation for m in x.measures] == ["AVG"] * 7
    assert [e.output_name for e in x.measure_names] == [
        "avg_rating", "avg_cabin_staff_service", "avg_entertainment", "avg_food_beverages",
        "avg_ground_service", "avg_seat_comfort", "avg_value_for_money"]  # manual-sort order, rating first
    assert x.validation.details["schema_bind"]["rows_on_empty_tables"] == 1  # one KPI row
    assert "GROUP BY" not in s[x.query_id].sql


def test_month_query(ba):
    _, q, s, _, _, _ = ba
    x = q["Month"]
    (d,) = x.dimensions
    assert d.output_name == "tmn_date" and d.sql == 'CAST(DATE_TRUNC(\'MONTH\', "ba_reviews_csv"."date") AS DATE)'
    assert [c.sql_type for c in x.output_schema] == ["DATE", "DOUBLE"]
    assert x.runtime_parameters.count("p_parameter_1") == 1
    assert [(o.output_name, o.direction) for o in x.sort] == [("tmn_date", "ASC")]


def test_selected_metric_case_and_parameter(ba):
    _, q, s, sdoc, _, _ = ba
    calc = next(c for c in q["Month"].calculated_expressions if c.caption == "Selected Metric")
    assert calc.status == "translated" and calc.parameters == ["p_parameter_1"]
    for col in ("rating", "cabin_staff_service", "entertainment", "food_beverages", "ground_service",
                "seat_comfort", "value_for_money"):
        assert f'"ba_reviews_csv"."{col}"' in calc.sql
    spec = next(p for p in sdoc.parameters if p.name == "p_parameter_1")
    assert spec.default == "Overall Rating" and spec.allowed_values == [
        "Overall Rating", "Cabin Staff Service", "Entertainment", "Food", "Ground Service", "Seat Comfort", "Value"]
    sql = s[q["Month"].query_id].sql
    assert "$p_parameter_1" in sql and "'Overall Rating' AS" not in sql  # bound, not concatenated
    # every allowed value binds; anything else is rejected before reaching SQL
    for v in spec.allowed_values:
        assert schema_bind(q["Month"], sql, [spec] + [p for p in sdoc.parameters
                                                       if p.name in q["Month"].runtime_parameters and p.name != spec.name])["ok"]
        bind([spec], {"p_parameter_1": v})
    with pytest.raises(BindingError):
        bind([spec], {"p_parameter_1": "Overall Rating'; DROP TABLE x; --"})


def test_aircraft_group_exact(ba):
    _, q, s, _, _, _ = ba
    x = q["Aircraft"]
    g = next(c for c in x.calculated_expressions if c.calc_class == "categorical-bin")
    assert g.status == "translated" and "'Boeing 777'" in g.sql and "'Boeing 777'" not in g.sql
    assert all(f"'{v}'" in g.sql for v in ("A320neo", "A320Neo", "A320NEO"))
    assert not any(fn in g.sql.upper() for fn in ("LOWER(", "UPPER(", "TRIM(", "NORMALIZE", "COLLATE"))
    assert "ELSE \"ba_reviews_csv\".\"aircraft\"" in g.sql  # unlisted values keep their own label
    assert [m.aggregation for m in x.measures] == ["AVG", "COUNT_ROWS"]  # both panes' measures preserved
    assert [(o.output_name, o.direction, o.origin) for o in x.sort][0] == (
        "avg_calculation_467529988195790848", "DESC", "shelf-sort")


def test_map_query_and_geography(ba):
    _, q, _, _, _, diags = ba
    x = q["Map"]
    assert [d.output_name for d in x.dimensions] == ["none_place"]
    (cs,) = x.client_side
    assert cs.output_column == "none_place" and cs.semantic_role == "[Country].[Name]"
    assert set(cs.generated_fields) == {"Latitude (generated)", "Longitude (generated)", "Geometry (generated)"}
    assert any(d.code == "GENERATED_GEOGRAPHY_CLIENT_SIDE" and d.query_id == x.query_id for d in diags.diagnostics)


def test_filters_scope_and_defaults(ba):
    _, q, _, _, _, _ = ba
    for name, x in q.items():
        shared = {f.field_instance.split("].[", 1)[1].rstrip("]"): f for f in x.filters if f.scope == "datasource"}
        assert set(shared) == SHARED
        assert shared["tmn:date:qk"].kind == "date_range"
        assert shared["tmn:date:qk"].default == {"all": False, "min": "2016-03-01", "max": "2023-10-01"}
        assert shared["none:seat_type:nk"].default == {"all": True, "values": []}
        assert shared["none:Continent:nk"].via_relationship == "rel:ba_reviews_csv->countries_csv:semi"
        actions = {f.filter_id for f in x.filters if f.kind == "action"}
        assert actions == {a for src, a in ACTIONS.items() if src != name}


def test_relationship_handling(ba):
    _, q, _, _, _, diags = ba
    for x in q.values():
        (j,) = x.joins
        assert (j.kind, j.applied, j.validated) == ("relationship_semi_join", "when_filter_active", False)
        assert j.on_sql == '"ba_reviews_csv"."place" = "countries_csv"."Country"'
        assert {t.tableau_name for t in x.source_tables} == {"ba_reviews.csv", "Countries.csv"}
    codes = {d.code for d in diags.diagnostics}
    assert {"RELATIONSHIP_CARDINALITY_UNDECLARED", "RELATIONSHIP_FILTER_UNVERIFIED"} <= codes


def test_confidence_levels_and_blockers(ba):
    _, q, _, _, _, diags = ba
    for x in q.values():
        v = x.validation
        assert (v.metadata_extracted, v.sql_generated, v.sql_syntax_validated, v.sql_schema_bound) == (True,) * 4
        assert (v.sql_execution_validated, v.results_validated_against_tableau) == (False, False)
        assert v.status == "blocked_missing_data" and v.highest_level == "sql_schema_bound"
        assert any("ba_reviews.csv" in b for b in v.blockers)
    codes = [d.code for d in diags.diagnostics]
    assert "CUSTOM_SQL_NONE" in codes and codes.count("SOURCE_DATA_MISSING") == 2
    assert "TABLEAU_USED_EXTRACT" in codes and "COLLATION_SEMANTICS_UNVERIFIED" in codes
