"""Export JSON Schema files for the Phase 2 outputs.

    python -m extractor.export_schemas            # writes schemas/*.schema.json
    python -m extractor.export_schemas --check    # exit 1 if committed schemas are stale

The schemas are generated from the Pydantic models, so the models stay the
single source of truth; the files let other tools (the React frontend, CI)
validate outputs without importing Python.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .layout_schema import LayoutDiagnostics, LayoutDocument, LayoutTree

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"
SCHEMAS = {
    "dashboard_layout.schema.json": LayoutDocument,
    "layout_tree.schema.json": LayoutTree,
    "layout_diagnostics.schema.json": LayoutDiagnostics,
}


def render() -> dict[str, str]:
    return {name: json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n"
            for name, model in SCHEMAS.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="extractor.export_schemas")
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
