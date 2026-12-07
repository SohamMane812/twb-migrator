"""Phase 5 backend additions: chart-spec endpoint, CORS, frontend fixture export."""
import json

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app

BA_DASH = "40195db4-6c77-4599-a9a3-3b8978f0c9dd"
SALES_DASH = "22222222-0000-0000-0000-000000000001"


def test_chart_specs_endpoint(client):
    r = client.get(f"/api/dashboards/{BA_DASH}/chart-specs")
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["spec_version"] == "0.5.0" and len(body["specs"]) == 4
    assert body["card_worksheets"][f"{BA_DASH}/3"] == "3163908f-5561-470f-bb06-17ca21e3adb6"
    kinds = {s["worksheet_name"]: s["kind"] for s in body["specs"]}
    assert kinds == {"summary": "kpi", "Month": "line", "Map": "filled_map", "Aircraft": "bar"}
    sales = client.get(f"/api/dashboards/{SALES_DASH}/chart-specs").json()
    assert {s["worksheet_name"] for s in sales["specs"]} == {"Kpis", "ByRegion", "ByMonth", "ByGroup", "Ranked"}
    r = client.get("/api/dashboards/nope/chart-specs")
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_dashboard"
    assert "/api/dashboards/{dashboard_id}/chart-specs" in client.get("/openapi.json").json()["paths"]


def test_cors_allows_configured_origin_only(client):
    ok = client.get("/api/dashboards", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    pre = client.options("/api/queries/x/execute", headers={"Origin": "http://127.0.0.1:5173",
                                                            "Access-Control-Request-Method": "POST",
                                                            "Access-Control-Request-Headers": "content-type"})
    assert pre.status_code == 200 and pre.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    bad = client.get("/api/dashboards", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


@pytest.mark.parametrize("origins", ["*", ["*"], ["http://localhost:5173/path"], "http://localhost:5173"])
def test_invalid_cors_config(backend_workspace, origins):
    cfg = dict(backend_workspace["cfg"], cors_origins=origins)
    backend_workspace["config"].write_text(json.dumps(cfg), encoding="utf-8")
    with TestClient(create_app(str(backend_workspace["config"]))) as c:
        assert c.get("/health").json()["status"] == "error"


def test_export_frontend_fixtures(backend_workspace, tmp_path):
    from backend.export_frontend_fixtures import main
    out = tmp_path / "fixtures"
    assert main(["--config", str(backend_workspace["config"]), "--out", str(out)]) == 0
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    by_wb = {d["workbook_id"]: d for d in index["dashboards"]}
    assert set(by_wb) == {"ba", "sales"}
    for name in by_wb["ba"]["executes"]:
        assert json.loads((out / name).read_text(encoding="utf-8"))["status"] == 424
    sales = [json.loads((out / n).read_text(encoding="utf-8")) for n in by_wb["sales"]["executes"]]
    assert sorted(x["status"] for x in sales) == [200, 200, 200, 200, 422]
    assert all(x["body"]["data_provenance"]["synthetic"] for x in sales if x["status"] == 200)
    specs = json.loads((out / by_wb["sales"]["files"]["chart_specs"]).read_text(encoding="utf-8"))
    assert specs["status"] == 200 and specs["body"]["specs"]
