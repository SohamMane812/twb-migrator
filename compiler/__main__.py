"""CLI:  python -m compiler <phase-output-dir> [--data-dir DIR] [--date-format FMT]

Reads Phase 1 workbook.json (required) and Phase 2 dashboard_layout.json
(optional, used for card mapping) from the output directory, and writes
query_objects.json, query_mapping.json, sql_queries.json,
query_diagnostics.json, query_report.md and query_manifest.json next to them.

--data-dir points at a folder holding the source files under their Tableau
names (e.g. orders.csv). Only then are queries executed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from extractor.layout_schema import LayoutDocument
from extractor.schema import Workbook

from .build import build_queries, write_query_outputs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler", description="Phase 3: query reconstruction")
    ap.add_argument("output_dir", type=Path, help="folder with Phase 1/2 JSON (e.g. output/british_airways_reviews)")
    ap.add_argument("--data-dir", type=Path, help="folder containing the source data files (optional)")
    ap.add_argument("--date-format", help="strptime format for date columns when loading text files, e.g. %%d/%%m/%%Y")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    wb_path = args.output_dir / "workbook.json"
    if not wb_path.is_file():
        print(f"error: {wb_path} not found - run the extractor first", file=sys.stderr)
        return 2
    wb = Workbook.model_validate_json(wb_path.read_text(encoding="utf-8"))
    lay_path = args.output_dir / "dashboard_layout.json"
    layout = LayoutDocument.model_validate_json(lay_path.read_text(encoding="utf-8")) if lay_path.is_file() else None
    if layout is None:
        print("note: dashboard_layout.json not found; card mapping uses Phase 1 zones")
    if args.data_dir is not None and not args.data_dir.is_dir():
        print(f"error: --data-dir {args.data_dir} is not a folder", file=sys.stderr)
        return 2

    qdoc, sdoc, mapping, diags = build_queries(wb, layout, args.data_dir, args.date_format)
    write_query_outputs(qdoc, sdoc, mapping, diags, args.output_dir)
    print(f"{'worksheet':<14} {'status':<22} highest level")
    for q in qdoc.queries:
        print(f"{q.worksheet_name:<14} {q.validation.status:<22} {q.validation.highest_level}")
    s = diags.summary
    print(f"queries={s['queries']} by_status={s['by_status']} diagnostics={s['diagnostics_by_severity']}")
    print(f"Wrote {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
