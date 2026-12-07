"""Record real API responses as frontend contract fixtures.

    python -m backend.export_frontend_fixtures                       # uses ./backend_config.json
    python -m backend.export_frontend_fixtures --out frontend/src/test/fixtures/generated

The app is called in-process (FastAPI TestClient); no server is started. For every configured
dashboard it saves the list, detail, cards and chart-specs responses, and the execute response
(status + body) of every card with default parameters. The frontend's contract tests validate
these files with the same zod schemas the app uses, so a backend/frontend mismatch fails a test.

Synthetic workbooks stay labelled by the backend (data_provenance.synthetic = true).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_OUT = Path("frontend") / "src" / "test" / "fixtures" / "generated"


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def _write(path: Path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="backend.export_frontend_fixtures")
    ap.add_argument("--config", default="backend_config.json")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    from fastapi.testclient import TestClient

    from .app import create_app

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    index = {"note": "Recorded from the backend by backend.export_frontend_fixtures. Do not edit by hand.",
             "dashboards": []}
    with TestClient(create_app(args.config)) as c:
        health = c.get("/health").json()
        _write(out / "health.json", health)
        listing = c.get("/api/dashboards")
        if listing.status_code != 200:
            print(f"error: /api/dashboards returned {listing.status_code}: {listing.text[:300]}", file=sys.stderr)
            return 2
        _write(out / "dashboards.json", listing.json())
        for d in listing.json()["dashboards"]:
            did, wid = d["dashboard_id"], _safe(d["workbook_id"])
            entry = {"dashboard_id": did, "workbook_id": d["workbook_id"], "files": {}, "executes": []}
            for key, url in (("detail", f"/api/dashboards/{did}"), ("cards", f"/api/dashboards/{did}/cards"),
                             ("chart_specs", f"/api/dashboards/{did}/chart-specs")):
                r = c.get(url)
                name = f"{wid}__{key}.json"
                _write(out / name, {"status": r.status_code, "body": r.json()})
                entry["files"][key] = name
            cards = c.get(f"/api/dashboards/{did}/cards").json().get("cards", [])
            for card in cards:
                if not card.get("query_id"):
                    continue
                r = c.post(f"/api/queries/{card['query_id']}/execute",
                           json={"parameters": {}, "card_id": card["card_id"]})
                name = f"{wid}__execute__{_safe(card['component_id'])}.json"
                _write(out / name, {"status": r.status_code, "card_id": card["card_id"],
                                    "query_id": card["query_id"], "body": r.json()})
                entry["executes"].append(name)
            index["dashboards"].append(entry)
    _write(out / "index.json", index)
    n = len(list(out.glob("*.json")))
    print(f"Wrote {n} fixture files to {out}")
    for e in index["dashboards"]:
        print(f"  {e['workbook_id']}: {len(e['executes'])} card executions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
