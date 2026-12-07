"""Phase 3 execution semantics on SYNTHETIC data (tests/fixtures/SYNTHETIC_sales_data).

Every expected value below was calculated by hand from the 7 synthetic order
rows; it checks that the generated SQL computes what Tableau's rules say. It
says nothing about British Airways results and nothing is compared with Tableau.

orders.csv (date, region, segment, product, sales, qty):
 1 2024-01-05 East     Consumer  'Widget A'      100  2
 2 2024-01-20 West     Corporate 'Widget<NBSP>B'  50  1
 3 2024-02-03 East     Corporate 'widget a'       30  3
 4 2024-02-14 North    Consumer  'Gadget'         70  5
 5 2024-03-01 West     Consumer  'Widget B'       20  4
 6 2024-03-15 Atlantis Consumer  'Gadget'         10  1   (no region match)
 7 (null)     East     Consumer  'Widget A'        5  1
regions.csv: East/Atlantic, West/Pacific, North/Atlantic, South/Pacific
Default date filter keeps months 2024-01..2024-03 and drops NULL dates -> rows 1-6.
"""
import datetime as dt

import pytest

from compiler.bindings import BindingError
from compiler.validation import execute

from .conftest import SYN_SALES, SYN_SALES_DATA, build_queries_for


@pytest.fixture(scope="module")
def sales():
    wb, doc, layout, qdoc, sdoc, mapping, diags = build_queries_for(SYN_SALES, SYN_SALES_DATA)
    q = {x.worksheet_name: x for x in qdoc.queries}
    specs = {p.name: p for p in sdoc.parameters}
    sql = {x.query_id: x.sql for x in sdoc.queries}

    def run(name, **values):
        x = q[name]
        r = execute(x, sql[x.query_id], [specs[n] for n in x.runtime_parameters], SYN_SALES_DATA, values)
        assert r["ok"], r
        return r["rows"]
    return q, run, diags, mapping


def _round(rows):
    return [{k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows]


def test_execution_is_labelled_synthetic(sales):
    q, _, _, _ = sales
    for name in ("ByRegion", "ByMonth", "Kpis", "ByZone", "ByGroup"):
        v = q[name].validation
        assert v.status == "executable" and v.sql_execution_validated and v.execution_data == "synthetic-fixture"
        assert v.results_validated_against_tableau is False


def test_group_by_and_shelf_sort(sales):
    _, run, _, _ = sales
    # DESC by SUM(sales); West/North tie at 70 -> secondary ascending region
    assert run("ByRegion") == [{"none_region": "East", "sum_sales": 130.0}, {"none_region": "North", "sum_sales": 70.0},
                               {"none_region": "West", "sum_sales": 70.0}, {"none_region": "Atlantis", "sum_sales": 10.0}]


def test_parameter_case_responds_to_selection(sales):
    _, run, _, _ = sales
    jan, feb, mar = dt.date(2024, 1, 1), dt.date(2024, 2, 1), dt.date(2024, 3, 1)
    assert _round(run("ByMonth")) == [{"tmn_order_date": jan, "avg_calculation_picked": 75.0},
                                      {"tmn_order_date": feb, "avg_calculation_picked": 50.0},
                                      {"tmn_order_date": mar, "avg_calculation_picked": 15.0}]
    assert _round(run("ByMonth", p_parameter_1="Quantity")) == [
        {"tmn_order_date": jan, "avg_calculation_picked": 1.5}, {"tmn_order_date": feb, "avg_calculation_picked": 4.0},
        {"tmn_order_date": mar, "avg_calculation_picked": 2.5}]
    with pytest.raises(BindingError):
        run("ByMonth", p_parameter_1="Profit")


def test_measure_names_and_table_count(sales):
    q, run, _, _ = sales
    assert [e.output_name for e in q["Kpis"].measure_names] == ["sum_sales", "cnt_orders_csv_aaa111", "avg_quantity"]
    assert _round(run("Kpis")) == [{"avg_quantity": 2.6667, "sum_sales": 280.0, "cnt_orders_csv_aaa111": 6}]


def test_group_matching_is_exact(sales):
    _, run, _, _ = sales
    # 'Widget<NBSP>B' is listed -> Widgets; 'Widget B' (normal space) and 'widget a' (case) are not
    assert run("ByGroup") == [{"product_group": "Gadgets", "cnt_orders_csv_aaa111": 2},
                              {"product_group": "Widget B", "cnt_orders_csv_aaa111": 1},
                              {"product_group": "Widgets", "cnt_orders_csv_aaa111": 2},
                              {"product_group": "widget a", "cnt_orders_csv_aaa111": 1}]


def test_related_dimension_left_join_keeps_unmatched(sales):
    q, run, _, _ = sales
    (j,) = q["ByZone"].joins
    assert j.kind == "relationship_left_join" and not j.validated
    assert run("ByZone") == [{"none_zone": "Atlantic", "sum_sales": 200.0}, {"none_zone": "Pacific", "sum_sales": 70.0},
                             {"none_zone": None, "sum_sales": 10.0}]  # Atlantis has no region row


def test_runtime_filters(sales):
    _, run, _, _ = sales
    kpi = lambda **v: _round(run("Kpis", **v))[0]  # noqa: E731
    assert kpi(f_none_segment_nk_all=False, f_none_segment_nk_values=["Corporate"])["sum_sales"] == 80.0
    assert kpi(f_product_group_all=False, f_product_group_values=["Widgets"])["sum_sales"] == 150.0
    # related-table filter via semi-join: Pacific -> West rows 2 and 5 only; Atlantis excluded
    assert run("ByRegion", f_none_zone_nk_all=False, f_none_zone_nk_values=["Pacific"]) == [
        {"none_region": "West", "sum_sales": 70.0}]
    # date range: February only
    feb = kpi(f_tmn_order_date_qk_min="2024-02-01", f_tmn_order_date_qk_max="2024-02-01")
    assert (feb["sum_sales"], feb["cnt_orders_csv_aaa111"]) == (100.0, 2)
    # clearing the date filter brings back the NULL-date row
    allr = kpi(f_tmn_order_date_qk_all=True)
    assert (allr["sum_sales"], allr["cnt_orders_csv_aaa111"]) == (285.0, 7)
    # combined filters
    both = kpi(f_none_segment_nk_all=False, f_none_segment_nk_values=["Consumer"],
               f_none_zone_nk_all=False, f_none_zone_nk_values=["Atlantic"])
    assert (both["sum_sales"], both["cnt_orders_csv_aaa111"]) == (170.0, 2)  # rows 1 and 4


def test_filter_action(sales):
    q, run, _, mapping = sales
    a = "a_actionregion_1"
    jan, feb = dt.date(2024, 1, 1), dt.date(2024, 2, 1)
    assert run("ByMonth", **{f"{a}_active": True, f"{a}_values": ["East"]}) == [
        {"tmn_order_date": jan, "avg_calculation_picked": 100.0}, {"tmn_order_date": feb, "avg_calculation_picked": 30.0}]
    assert run("ByMonth", **{f"{a}_active": False, f"{a}_values": ["East"]})[0]["avg_calculation_picked"] == 75.0
    (act,) = mapping.dashboards[0].actions
    assert set(act.target_query_ids) == {q[n].query_id for n in ("ByMonth", "Kpis", "ByGroup")}
    assert not any(f.kind == "action" for f in q["ByRegion"].filters)  # source sheet is not filtered


def test_unsupported_table_calc_produces_no_sql(sales):
    q, _, diags, _ = sales
    x = q["Ranked"]
    assert x.validation.status == "unsupported" and x.sql_id is None and x.validation.sql_generated is False
    assert "RANK()" in x.unsupported[0]
    assert any(d.code == "UNSUPPORTED_SEMANTICS" and d.query_id == x.query_id for d in diags.diagnostics)


def test_binding_rejects_bad_values(sales):
    _, run, _, _ = sales
    with pytest.raises(BindingError):
        run("Kpis", f_none_segment_nk_values="Consumer")  # not a list
    with pytest.raises(BindingError):
        run("Kpis", f_tmn_order_date_qk_min="01/02/2024")  # not ISO
    with pytest.raises(BindingError):
        run("Kpis", not_a_parameter=1)
