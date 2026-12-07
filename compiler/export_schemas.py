"""Export JSON Schema files for the Phase 3 outputs into schemas/.

    python -m compiler.export_schemas            # write
    python -m compiler.export_schemas --check    # exit 1 if stale
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .query_schema import QueryDiagnostics, QueryDocument, QueryMapping, SqlDocument

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"
SCHEMAS = {
    "query_objects.schema.json": QueryDocument,
    "query_mapping.schema.json": QueryMapping,
    "sql_queries.schema.json": SqlDocument,
    "query_diagnostics.schema.json": QueryDiagnostics,
}


def render() -> dict[str, str]:
    return {n: json.dumps(m.model_json_schema(), indent=2, ensure_ascii=False) + "\n" for n, m in SCHEMAS.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler.export_schemas")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    rendered = render()
    if args.check:
        stale = [n for n, t in rendered.items()
                 if not (SCHEMA_DIR / n).exists() or (SCHEMA_DIR / n).read_text(encoding="utf-8") != t]
        print("stale:" if stale else "schemas up to date", *stale)
        return 1 if stale else 0
    SCHEMA_DIR.mkdir(exist_ok=True)
    for n, t in rendered.items():
        (SCHEMA_DIR / n).write_text(t, encoding="utf-8", newline="\n")
        print("wrote", SCHEMA_DIR.name + "/" + n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
