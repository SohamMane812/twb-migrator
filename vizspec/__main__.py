"""CLI:  python -m vizspec <phase-output-dir>

Reads workbook.json, query_objects.json and sql_queries.json from the folder and writes
chart_specs.json next to them (for inspection; the backend builds the same specs in memory).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from compiler.query_schema import QueryDocument, SqlDocument
from extractor.schema import Workbook

from .builder import build_chart_specs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vizspec", description="Phase 5: build ChartSpecs from Phase 1-3 JSON")
    ap.add_argument("output_dir", type=Path)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    d = args.output_dir
    missing = [n for n in ("workbook.json", "query_objects.json", "sql_queries.json") if not (d / n).is_file()]
    if missing:
        print(f"error: {missing} not found in {d.name} - run the extractor and compiler first", file=sys.stderr)
        return 2
    wb = Workbook.model_validate_json((d / "workbook.json").read_text(encoding="utf-8"))
    qdoc = QueryDocument.model_validate_json((d / "query_objects.json").read_text(encoding="utf-8"))
    sdoc = SqlDocument.model_validate_json((d / "sql_queries.json").read_text(encoding="utf-8"))
    doc = build_chart_specs(wb, qdoc, sdoc)
    text = json.dumps(doc.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    (d / "chart_specs.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"{'worksheet':<16} {'kind':<12} {'resolution':<11} confidence  rule")
    for s in doc.specs:
        print(f"{s.worksheet_name:<16} {s.kind:<12} {s.inference.resolution:<11} {s.inference.confidence:<11} "
              f"{s.inference.rule}")
    print(f"Wrote {d / 'chart_specs.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
