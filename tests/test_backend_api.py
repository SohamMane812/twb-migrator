"""Phase 4 API tests.

The executable workbook is SYNTHETIC (tests/fixtures/SYNTHETIC_sales_*). Expected
values are the hand calculations documented in tests/test_query_synthetic.py; they
are not British Airways results. British Airways has no data, so its queries must
answer with missing_data_source.
"""
import json

import pytest

BA_DASH = "40195db4-6c77-4599-a9a3-3b8978f0c9dd"
SALES_DASH = "22222222-0000-0000-0000-000000000001"
Q = {n: f"q_11111111-0000-0000-0000-00000000000{i}" for i, n in
     enumerate(["ByRegion", "ByMonth", "Kpis", "ByZone", "ByGroup", "Ranked"], 1)}
BA_MONTH = "q_3163908f-5561-470f-bb06-17ca21e3adb6"


def _rows(r):
    assert r.status_code == 200, r.json()
    return r.json()["rows"]


def ex(client, q, **params):
    return client.post(f"/api/queries/{q}/execute", json={"parameters": params})


# ---------------------------------------------------------------- startup / discovery
def test_startup_health_and_docs(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and {w["workbook_id"] for w in h["workbooks"]} == {"ba", "sales"}
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    for path in ("/health", "/api/dashboards", "/api/dashboards/{dashboard_id}", "/api/dashboards/{dashboard_id}/cards",
                 "/api/queries/{query_id}/metadata", "/api/queries/{query_id}/execute",
                 "/api/dashboards/{dashboard_id}/execute"):
        assert path in spec["paths"], path


def test_dashboard_discovery(client):
    ds = {d["dashboard_id"]: d for d in client.get("/api/dashboards").json()["dashboards"]}
    assert set(ds) == {BA_DASH, SALES_DASH}
    assert ds[BA_DASH]["data_label"] == "user-supplied" and ds[BA_DASH]["cards_execution_ready"] == 0
    assert ds[SALES_DASH]["data_label"] == "synthetic-fixture" and ds[SALES_DASH]["cards_execution_ready"] == 4
    d = client.get(f"/api/dashboards/{BA_DASH}").json()
    assert d["name"] == "Dashboard 1" and d["size"]["width_px"] == 1200
    assert len(d["layout"]["components"]) == 13 and len(d["cards"]) == 4
    assert "p_parameter_1" in {p["name"] for p in d["parameters"]}
    r = client.get("/api/dashboards/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_dashboard"


def test_cards_resolve_the_chain(client):
    cards = client.get(f"/api/dashboards/{BA_DASH}/cards").json()
    month = next(c for c in cards["cards"] if c["worksheet"] == "Month")
    assert month["card_id"] == f"{BA_DASH}/3" and month["query_id"] == BA_MONTH
    assert month["worksheet_id"] == "3163908f-5561-470f-bb06-17ca21e3adb6"
    assert month["pixels_snapped"] == {"x": 220.0, "y": 110.0, "w": 444.0, "h": 280.0}
    assert month["execution_ready"] is False and month["metadata_status"] == "blocked_missing_data"
    assert sorted(month["blocked_by"]) == ["missing: Countries.csv", "missing: ba_reviews.csv"]
    pick = next(c for c in cards["controls"] if c["parameter_id"])
    assert pick["label"] == "Pick a metric" and len(pick["affects_card_ids"]) == 3
    assert pick["runtime_parameters"][0]["allowed_values"][0] == "Overall Rating"
    assert len(cards["actions"]) == 3 and all(len(a["target_card_ids"]) == 3 for a in cards["actions"])


def test_query_metadata(client):
    m = client.get(f"/api/queries/{BA_MONTH}/metadata").json()
    assert m["worksheet"]["name"] == "Month" and m["supported"] is True
    assert m["validation"]["status"] == "blocked_missing_data" and m["readiness"]["ready"] is False
    assert m["datasource"]["tableau_extract_snapshot"] == "02/28/2025 07:16:55 PM"
    assert {p["name"] for p in m["parameters"]} >= {"p_parameter_1", "f_tmn_date_qk_min"}
    assert m["card_ids"] == [f"{BA_DASH}/3"] and m["sql"].startswith("SELECT")
    assert client.get("/api/queries/q_nope/metadata").json()["error"]["code"] == "unknown_query"


# ---------------------------------------------------------------- execution
def test_ba_card_reports_missing_data(client):
    r = client.post(f"/api/queries/{BA_MONTH}/execute", json={"card_id": f"{BA_DASH}/3"})
    assert r.status_code == 424
    e = r.json()["error"]
    assert e["code"] == "missing_data_source"
    assert {s["table"] for s in e["details"]["required_sources"]} == {"ba_reviews.csv", "Countries.csv"}
    assert "rows" not in r.json()


def test_errors_do_not_leak_paths(client, backend_workspace):
    root = str(backend_workspace["root"].resolve())
    for r in (client.post(f"/api/queries/{BA_MONTH}/execute", json={}),
              client.post(f"/api/dashboards/{BA_DASH}/execute", json={}),
              client.get("/api/dashboards/nope"), client.get("/health")):
        text = r.text
        assert root not in text and root.replace("\\", "/") not in text and "Traceback" not in text


def test_synthetic_execution_and_contract(client):
    r = client.post(f"/api/queries/{Q['ByMonth']}/execute", json={"card_id": f"{SALES_DASH}/12"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "ok" and body["card_id"] == f"{SALES_DASH}/12"
    assert [(c["name"], c["sql_type"], c["json_type"], c["role"]) for c in body["columns"]] == [
        ("tmn_order_date", "DATE", "date", "dimension"), ("avg_calculation_picked", "DOUBLE", "number", "measure")]
    assert body["rows"] == [["2024-01-01", 75.0], ["2024-02-01", 50.0], ["2024-03-01", 15.0]]
    assert body["row_count"] == 3 and body["has_more"] is False
    prov = body["data_provenance"]
    assert prov["synthetic"] is True and prov["label"] == "synthetic-fixture"
    assert prov["tableau_snapshot"]["results_validated_against_snapshot"] is False
    assert body["parameters"]["effective"]["p_parameter_1"] == "Sales"
    assert "p_parameter_1" in body["parameters"]["defaulted"]
    date_f = next(f for f in body["filters"] if f["kind"] == "date_range")
    assert date_f["active"] is True and date_f["values"]["f_tmn_order_date_qk_min"] == "2024-01-01"


def test_metric_selection_changes_results(client):
    assert _rows(ex(client, Q["ByMonth"], p_parameter_1="Quantity")) == [
        ["2024-01-01", 1.5], ["2024-02-01", 4.0], ["2024-03-01", 2.5]]
    r = ex(client, Q["ByMonth"], p_parameter_1="Profit")
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_parameter"
    assert r.json()["error"]["details"]["allowed_values"] == ["Sales", "Quantity"]


def test_filter_changes_change_bindings_not_sql(client):
    sql_before = client.get(f"/api/queries/{Q['Kpis']}/metadata").json()["sql"]
    kpi = lambda **p: dict(zip(["sum_sales", "cnt", "avg_q"], _rows(ex(client, Q["Kpis"], **p))[0]))  # noqa: E731
    assert kpi()["sum_sales"] == 280.0
    assert kpi(f_none_segment_nk_all=False, f_none_segment_nk_values=["Corporate"])["sum_sales"] == 80.0
    assert kpi(f_product_group_all=False, f_product_group_values=["Widgets"])["sum_sales"] == 150.0
    assert kpi(f_tmn_order_date_qk_min="2024-02-01", f_tmn_order_date_qk_max="2024-02-01")["sum_sales"] == 100.0
    assert kpi(f_tmn_order_date_qk_all=True)["cnt"] == 7
    assert _rows(ex(client, Q["ByRegion"], f_none_zone_nk_all=False, f_none_zone_nk_values=["Pacific"])) == [
        ["West", 70.0]]
    a = "a_actionregion_1"
    assert _rows(ex(client, Q["ByMonth"], **{f"{a}_active": True, f"{a}_values": ["East"]})) == [
        ["2024-01-01", 100.0], ["2024-02-01", 30.0]]
    assert client.get(f"/api/queries/{Q['Kpis']}/metadata").json()["sql"] == sql_before


@pytest.mark.parametrize("params,code", [
    ({"no_such_param": 1}, "unknown_parameter"),
    ({"a_actionregion_1_active": True, "a_actionregion_1_values": ["East"]}, "unknown_parameter"),  # not a target
    ({"f_none_segment_nk_values": "Consumer"}, "invalid_parameter"),
    ({"f_none_segment_nk_all": "false"}, "invalid_parameter"),
    ({"f_tmn_order_date_qk_min": "01/02/2024"}, "invalid_parameter"),
])
def test_invalid_parameters_are_rejected_not_reset(client, params, code):
    r = ex(client, Q["ByRegion"], **params)
    assert r.status_code == 422 and r.json()["error"]["code"] == code


def test_unsupported_query(client):
    r = ex(client, Q["Ranked"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "unsupported_query"
    assert "RANK()" in r.json()["error"]["details"]["reasons"][0]


def test_pagination_and_limits(client):
    first = client.post(f"/api/queries/{Q['ByRegion']}/execute", json={"limit": 2}).json()
    assert first["rows"] == [["East", 130.0], ["North", 70.0]] and first["has_more"] and first["next_offset"] == 2
    rest = client.post(f"/api/queries/{Q['ByRegion']}/execute", json={"limit": 2, "offset": 2}).json()
    assert rest["rows"] == [["West", 70.0], ["Atlantis", 10.0]] and rest["has_more"] is False
    for body in ({"limit": 501}, {"limit": 0}, {"offset": -1}):
        r = client.post(f"/api/queries/{Q['ByRegion']}/execute", json=body)
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"


def test_requests_cannot_carry_sql_or_paths(client):
    for extra in ({"sql": "SELECT 1"}, {"data_dir": "C:/"}, {"path": "/etc/passwd"}):
        r = client.post(f"/api/queries/{Q['Kpis']}/execute", json={"parameters": {}, **extra})
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
    r = client.post(f"/api/queries/{Q['Kpis']}/execute", json={"card_id": f"{BA_DASH}/3"})
    assert r.status_code == 422  # card does not display this query


# ---------------------------------------------------------------- batch
def test_dashboard_batch_partial_failure(client):
    b = client.post(f"/api/dashboards/{SALES_DASH}/execute", json={"parameters": {"p_parameter_1": "Quantity"}}).json()
    assert b["status"] == "partial" and b["summary"] == {"requested": 5, "succeeded": 4, "failed": 1}
    by = {c["worksheet"]: c for c in b["cards"]}
    assert by["Ranked"]["ok"] is False and by["Ranked"]["error"]["code"] == "unsupported_query"
    assert by["ByMonth"]["result"]["rows"][0] == ["2024-01-01", 1.5]  # common parameter applied
    assert by["ByRegion"]["result"]["parameters"]["ignored"] == ["p_parameter_1"]  # not used by ByRegion


def test_dashboard_batch_common_filter_and_subset(client):
    body = {"parameters": {"f_none_zone_nk_all": False, "f_none_zone_nk_values": ["Pacific"]},
            "card_ids": [f"{SALES_DASH}/10", f"{SALES_DASH}/11"]}
    b = client.post(f"/api/dashboards/{SALES_DASH}/execute", json=body).json()
    assert b["status"] == "complete" and b["succeeded"] == [f"{SALES_DASH}/10", f"{SALES_DASH}/11"]
    by = {c["worksheet"]: c["result"]["rows"] for c in b["cards"]}
    assert by["ByRegion"] == [["West", 70.0]] and by["Kpis"][0][0] == 70.0
    r = client.post(f"/api/dashboards/{SALES_DASH}/execute", json={"card_ids": ["nope/1"]})
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_card"
    r = client.post(f"/api/dashboards/{SALES_DASH}/execute", json={"parameters": {"p_parameter_1": "Profit"}})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_parameter"  # whole request rejected


def test_ba_dashboard_batch_all_missing(client):
    b = client.post(f"/api/dashboards/{BA_DASH}/execute", json={}).json()
    assert b["status"] == "failed" and b["summary"]["failed"] == 4
    assert {c["error"]["code"] for c in b["cards"]} == {"missing_data_source"}


def test_swagger_examples_are_valid_for_every_query(client):
    """The pre-filled Swagger body and each query's example_request must be accepted by that query."""
    spec = client.get("/openapi.json").json()["components"]["schemas"]
    swagger_bodies = spec["ExecuteRequest"]["examples"] + spec["DashboardExecuteRequest"]["examples"]
    accepted = {200, 424}  # executed, or blocked only by missing data - never a parameter error
    query_ids = {c["query_id"] for d in client.get("/api/dashboards").json()["dashboards"]
                 for c in client.get(f"/api/dashboards/{d['dashboard_id']}/cards").json()["cards"]}
    for qid in sorted(query_ids):
        meta = client.get(f"/api/queries/{qid}/metadata").json()
        if not meta["supported"]:
            continue
        for body in [meta["example_request"], *spec["ExecuteRequest"]["examples"]]:
            r = client.post(f"/api/queries/{qid}/execute", json=body)
            assert r.status_code in accepted, (qid, body, r.json())
        assert set(meta["example_request"]["parameters"]) <= {p["name"] for p in meta["parameters"]}
    for d in client.get("/api/dashboards").json()["dashboards"]:
        for body in spec["DashboardExecuteRequest"]["examples"]:
            assert client.post(f"/api/dashboards/{d['dashboard_id']}/execute", json=body).status_code == 200
    assert swagger_bodies == [{"parameters": {}}, {"parameters": {}}]


def test_ba_summary_ignores_metric_parameter(client):
    """summary averages the 7 fixed rating columns (no 'Pick a metric'); the parameter is rejected, by design."""
    q = "q_f6f09e71-320d-4b2a-9b38-55aa50da48bb"
    meta = client.get(f"/api/queries/{q}/metadata").json()
    assert "p_parameter_1" not in {p["name"] for p in meta["parameters"]}
    assert meta["example_request"] == {"parameters": {}}
    r = client.post(f"/api/queries/{q}/execute", json={"parameters": {"p_parameter_1": "Food"}})
    assert r.status_code == 422 and r.json()["error"]["code"] == "unknown_parameter"
    month = client.get(f"/api/queries/{BA_MONTH}/metadata").json()
    assert month["example_request"] == {"parameters": {"p_parameter_1": "Overall Rating"}}
