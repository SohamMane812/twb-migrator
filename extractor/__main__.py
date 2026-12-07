"""CLI:  python -m extractor <workbook.twb> -o <output_dir> [--inventory legacy.json] [--canvas WxH]

Phase 1 files (workbook.json, dashboard.json, ...) are written first and are
unchanged by Phase 2. Phase 2 then adds dashboard_layout.json, layout_tree.json,
layout_diagnostics.json, layout_tree.txt and layout_manifest.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .layout import build_layout, layout_tree_text, write_layout_outputs
from .normalize import build_workbook, write_outputs, zone_tree_text
from .parse_workbook import load_twb


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="extractor", description="Extract and normalize a Tableau .twb")
    ap.add_argument("twb", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--inventory", type=Path, help="legacy inventory JSON to audit against the XML")
    ap.add_argument("--canvas", help="reference canvas WxH for dashboards without a fixed size, e.g. 1200x700")
    ap.add_argument("--phase1-only", action="store_true", help="skip Phase 2 layout outputs")
    args = ap.parse_args(argv)
    # Windows consoles/redirects may default to cp1252; the trees use box-drawing chars.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    # ---- Phase 1
    wb = build_workbook(args.twb)
    write_outputs(wb, args.output)
    doc = load_twb(args.twb)
    if args.inventory:
        from .audit import audit_inventory, render_markdown
        report = audit_inventory(json.loads(args.inventory.read_text(encoding="utf-8")), wb, doc)
        (args.output / "inventory_audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        (args.output / "inventory_audit.md").write_text(render_markdown(report), encoding="utf-8", newline="\n")
    print(zone_tree_text(wb))
    print(json.dumps(wb.counts, indent=2))

    # ---- Phase 2
    if not args.phase1_only:
        layout, tree, diags = build_layout(doc, wb, args.canvas)
        write_layout_outputs(layout, tree, diags, args.output)
        text = layout_tree_text(tree)
        (args.output / "layout_tree.txt").write_text(text, encoding="utf-8", newline="\n")
        print(text)
        for name, s in diags.summary["dashboards"].items():
            print(f"{name}: {s['components']} components, checks={s['checks']}, "
                  f"diagnostics={s['diagnostics_by_severity']}")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
