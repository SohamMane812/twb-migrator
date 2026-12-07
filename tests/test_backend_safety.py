"""Phase 4: data-source validation, read-only safety, integrity and configuration errors.

All data here is SYNTHETIC (copied from tests/fixtures/SYNTHETIC_sales_data and then
deliberately altered); nothing is British Airways data.
"""
import json
import os
import time

import duckdb
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from datasources import ColumnSpec, TableSpec, load_table

SALES_DASH = "22222222-0000-0000-0000-000000000001"
KPIS = "q_11111111-0000-0000-0000-000000000003"
BYREGION = "q_11111111-0000-0000-0000-000000000001"


def _client(ws):
    return TestClient(create_app(str(ws["config"])))


def _kpi(c):
    r = c.post(f"/api/queries/{KPIS}/execute", json={})
    return r


# ---------------------------------------------------------------- schema validation
def test_renamed_column_is_schema_mismatch(backend_workspace):
    f = backend_workspace["data"] / "sales" / "orders.csv"
    f.write_text(f.read_text(encoding="utf-8").replace("quantity", "qty", 1), encoding="utf-8")
    with _client(backend_workspace) as c:
        r = _kpi(c)
    assert r.status_code == 424 and r.json()["error"]["code"] == "schema_mismatch"
    (t,) = [t for t in r.json()["error"]["details"]["tables"] if not t["ok"]]
    assert t["missing_columns"] == ["quantity"] and t["extra_columns"] == ["qty"]


def test_bad_value_is_reported_not_coerced(backend_workspace):
    f = backend_workspace["data"] / "sales" / "orders.csv"
    f.write_text(f.read_text(encoding="utf-8").replace(",100.0,2", ",lots,2", 1), encoding="utf-8")
    with _client(backend_workspace) as c:
        r = _kpi(c)
    assert r.status_code == 424
    (t,) = [t for t in r.json()["error"]["details"]["tables"] if not t["ok"]]
    col = next(x for x in t["columns"] if x["name"] == "sales")
    assert col["failed"] == 1 and col["failed_examples"] == ["lots"]


def test_column_order_does_not_matter(backend_workspace):
    f = backend_workspace["data"] / "sales" / "regions.csv"
    lines = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join(",".join(reversed(l.split(","))) for l in lines) + "\n", encoding="utf-8")
    with _client(backend_workspace) as c:
        rows = c.post(f"/api/queries/{BYREGION}/execute",
                      json={"parameters": {"f_none_zone_nk_all": False, "f_none_zone_nk_values": ["Pacific"]}}).json()
    assert rows["rows"] == [["West", 70.0]]  # columns matched by name, not position


def test_missing_one_file(backend_workspace):
    (backend_workspace["data"] / "sales" / "regions.csv").unlink()
    with _client(backend_workspace) as c:
        r = _kpi(c)
        e = r.json()["error"]
        assert r.status_code == 424 and e["code"] == "missing_data_source"
        states = {s["table"]: s["state"] for s in e["details"]["required_sources"]}
        assert states == {"orders.csv": "loaded", "regions.csv": "missing"}
        b = c.post(f"/api/dashboards/{SALES_DASH}/execute", json={}).json()
        assert b["status"] == "failed"


def test_data_change_is_picked_up(backend_workspace):
    with _client(backend_workspace) as c:
        assert _kpi(c).json()["rows"][0][0] == 280.0
        f = backend_workspace["data"] / "sales" / "orders.csv"
        txt = f.read_text(encoding="utf-8").replace(",100.0,2", ",1000.0,2", 1)
        time.sleep(0.01)
        f.write_text(txt, encoding="utf-8")
        os.utime(f, None)
        assert _kpi(c).json()["rows"][0][0] == 1180.0
        prov = _kpi(c).json()["data_provenance"]
        assert prov["synthetic"] and {s["table"] for s in prov["sources"]} == {"orders.csv", "regions.csv"}


# ---------------------------------------------------------------- read-only and integrity
def test_query_connection_is_read_only_and_sandboxed(backend_workspace):
    app = create_app(str(backend_workspace["config"]))
    with TestClient(app) as c:
        assert _kpi(c).status_code == 200
        st = app.state.backend
        b = st.catalog.bundles["sales"]
        con = st.sources.state(b, "federated.syn5").con
        cur = con.cursor()
        for sql in ("CREATE TABLE x(a INT)", "DELETE FROM orders_csv", "COPY orders_csv TO 'x.csv'",
                    "SELECT * FROM read_csv('regions.csv')", "SET enable_external_access = true"):
            with pytest.raises(duckdb.Error):
                cur.execute(sql)


def test_tampered_sql_is_refused(backend_workspace, tmp_path):
    import shutil
    out = tmp_path / "sales_out"
    shutil.copytree(backend_workspace["cfg"]["workbooks"][1]["output_dir"], out)
    p = out / "sql_queries.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    q = next(x for x in doc["queries"] if x["query_id"] == KPIS)
    q["sql"] = q["sql"].replace("SUM(", "MAX(", 1)  # hash no longer matches
    p.write_text(json.dumps(doc), encoding="utf-8")
    cfg = dict(backend_workspace["cfg"])
    cfg["workbooks"] = [dict(cfg["workbooks"][1], output_dir=str(out))]
    backend_workspace["config"].write_text(json.dumps(cfg), encoding="utf-8")
    with _client(backend_workspace) as c:
        h = c.get("/health").json()
        assert h["status"] == "error" and "sha256" in json.dumps(h["workbooks"])
        assert c.get("/api/dashboards").json()["dashboards"] == []


def test_display_sql_is_never_executed(backend_workspace):
    app = create_app(str(backend_workspace["config"]))
    b = app.state.backend.catalog.bundles["sales"]
    s = b.sql_by_query[KPIS]
    s.display_sql_with_defaults = "SELECT 'not this' AS x"
    with TestClient(app) as c:
        r = _kpi(c)
    assert r.status_code == 200 and [col["name"] for col in r.json()["columns"]][0] == "sum_sales"


# ---------------------------------------------------------------- configuration errors
def test_missing_config_file(tmp_path):
    with TestClient(create_app(str(tmp_path / "absent.json"))) as c:
        h = c.get("/health").json()
        assert h["status"] == "error" and "absent.json" in h["configuration"]["error"]
        r = c.get("/api/dashboards")
        assert r.status_code == 503 and r.json()["error"]["code"] == "configuration_error"
        assert str(tmp_path) not in r.text


def test_broken_workbook_degrades_only_itself(backend_workspace):
    cfg = dict(backend_workspace["cfg"])
    cfg["workbooks"] = cfg["workbooks"] + [{"id": "ghost", "output_dir": "nowhere"}]
    backend_workspace["config"].write_text(json.dumps(cfg), encoding="utf-8")
    with _client(backend_workspace) as c:
        h = c.get("/health").json()
        assert h["status"] == "degraded"
        assert next(w for w in h["workbooks"] if w["workbook_id"] == "ghost")["status"] == "error"
        assert _kpi(c).status_code == 200


@pytest.mark.parametrize("bad", [
    {"workbooks": "x"}, {"workbooks": [{"id": "a b", "output_dir": "o"}]},
    {"workbooks": [{"id": "a", "output_dir": "o", "data_label": "real-ba"}]},
    {"workbooks": [{"id": "a", "output_dir": "o", "sql": "x"}]},
    {"workbooks": [], "default_limit": 10, "max_rows": 5},
])
def test_invalid_config_values(tmp_path, bad):
    p = tmp_path / "c.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    with TestClient(create_app(str(p))) as c:
        assert c.get("/health").json()["status"] == "error"


# ---------------------------------------------------------------- loader units
def test_loader_en_gb_dates_day_first(tmp_path):
    f = tmp_path / "r.csv"
    f.write_text("d,n\n05/03/2016,1\n13/12/2019,\n", encoding="utf-8")
    con = duckdb.connect()
    rep = load_table(con, TableSpec("t", "r.csv", [ColumnSpec("d", "DATE"), ColumnSpec("n", "BIGINT")],
                                    locale="en_GB"), f)
    assert rep.ok and rep.columns[0].date_format == "%d/%m/%Y"
    assert [str(r[0]) for r in con.execute("SELECT d FROM t ORDER BY d").fetchall()] == ["2016-03-05", "2019-12-13"]
    con2 = duckdb.connect()
    us = load_table(con2, TableSpec("t", "r.csv", [ColumnSpec("d", "DATE"), ColumnSpec("n", "BIGINT")],
                                    locale="en_US"), f)
    assert not us.ok  # 13/12/2019 cannot be month-first: refused, not guessed


def test_json_serialization_of_types():
    from backend.serialization import json_kind, to_json
    import datetime as dt
    import decimal
    p = {}
    assert to_json([dt.date(2024, 1, 1), decimal.Decimal("1.10"), float("nan"), None], p) == ["2024-01-01", "1.10",
                                                                                              None, None]
    assert p == {"non_finite": 1}
    assert (json_kind("DECIMAL(18,3)"), json_kind("HUGEINT"), json_kind("DATE")) == ("decimal-string", "integer", "date")
