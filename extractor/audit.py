"""Audit a legacy inventory JSON (from inspect_twb.py) against the XML-derived IR.

Each finding is one of:
  match    - inventory claim agrees with the XML
  mismatch - inventory claim disagrees with the XML
  gap      - information present in the XML that the inventory does not carry
  note     - classification/interpretation issue worth knowing
"""
from __future__ import annotations

from typing import Any

from .parse_workbook import TwbDocument, strip_quotes
from .schema import Workbook


def _flatten(zones: list[dict]) -> list[dict]:
    out = []
    for z in zones:
        out.append(z)
        out.extend(_flatten(z.get("children", [])))
    return out


class _Report:
    def __init__(self):
        self.findings: list[dict[str, Any]] = []

    def add(self, status, area, subject, detail, evidence=None):
        self.findings.append({"status": status, "area": area, "subject": subject, "detail": detail,
                              "evidence": evidence})

    def check(self, area, subject, inv, xml, evidence=None):
        if inv == xml:
            self.add("match", area, subject, f"{inv!r}", evidence)
        else:
            self.add("mismatch", area, subject, f"inventory={inv!r} xml={xml!r}", evidence)


def audit_inventory(inv: dict, wb: Workbook, doc: TwbDocument) -> dict:
    r = _Report()

    # --- traceability: every inventory xpath must resolve to exactly one element
    bad = []

    def collect(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "source_xpath" and isinstance(v, str) and len(doc.resolve(v)) != 1:
                    bad.append(v)
                collect(v)
        elif isinstance(o, list):
            for v in o:
                collect(v)
    collect(inv)
    r.add("match" if not bad else "mismatch", "traceability", "inventory source_xpath values",
          "all resolve to exactly one XML element" if not bad else f"unresolvable: {bad}")

    # --- workbook metadata and counts
    md = inv.get("workbook_metadata", {})
    r.check("workbook", "version", md.get("version"), wb.source.tableau_version)
    r.check("workbook", "source_build", md.get("source_build"), wb.source.source_build)
    for k in ("dashboards", "worksheets", "dashboard_zones", "actions"):
        r.check("counts", k, inv.get("counts", {}).get(k), wb.counts.get(k))

    # --- dashboards and zones
    inv_dash = {d["name"]: d for d in inv.get("dashboards", [])}
    for d in wb.dashboards:
        idash = inv_dash.get(d.name)
        if not idash:
            r.add("mismatch", "dashboard", d.name, "missing from inventory", d.source.xpath)
            continue
        r.check("dashboard", f"{d.name} size", (idash.get("width_px"), idash.get("height_px")),
                (d.size.width_px, d.size.height_px), d.source.xpath)
        inv_zones = {z["zone_id"]: z for z in _flatten(idash.get("zones", []))}
        r.check("dashboard", f"{d.name} zone ids", sorted(inv_zones), sorted(d.zones), d.source.xpath)
        for zid, z in d.zones.items():
            iz = inv_zones.get(zid)
            if not iz:
                continue
            subj = f"zone {zid}"
            r.check("zone", f"{subj} kind", iz.get("kind"), z.kind, z.source.xpath)
            r.check("zone", f"{subj} xpath", iz.get("source_xpath"), z.source.xpath, z.source.xpath)
            raw = z.layout.raw.model_dump() if z.layout.raw else None
            r.check("zone", f"{subj} raw geometry",
                    {k: float(v) for k, v in iz.get("layout_raw", {}).items()} or None, raw, z.source.xpath)
            if z.style and not iz.get("style"):
                r.add("gap", "zone", f"{subj} style",
                      f"inventory style=[] but XML <zone-style> has {z.style}", z.source.xpath)
            if z.text:
                r.check("zone", f"{subj} text", iz.get("text"), z.text.text.strip(), z.text.source.xpath)
                fmt = [run.attributes for run in z.text.runs if run.attributes]
                if fmt:
                    r.add("gap", "zone", f"{subj} text formatting",
                          f"run formatting not in inventory: {fmt}", z.text.source.xpath)
            if z.role in ("filter_control", "parameter_control", "container", "spacer", "text"):
                r.add("note", "zone", f"{subj} role",
                      f"inventory kind {iz.get('kind')!r} is not a visualization card; IR role={z.role}, "
                      f"category={z.category}", z.source.xpath)
            if z.linked_filter_id:
                r.add("gap", "zone", f"{subj} filter definition",
                      f"control bound to {z.linked_filter_id} (shared-view filter) - inventory has no link",
                      z.source.xpath)

    # --- worksheets
    inv_ws = {w["name"]: w for w in inv.get("worksheets", [])}
    for w in wb.worksheets:
        iw = inv_ws.get(w.name)
        if not iw:
            r.add("mismatch", "worksheet", w.name, "missing from inventory", w.source.xpath)
            continue
        r.check("worksheet", f"{w.name} rows", iw.get("rows"), w.rows.raw, w.source.xpath)
        r.check("worksheet", f"{w.name} cols", iw.get("cols"), w.cols.raw, w.source.xpath)
        r.check("worksheet", f"{w.name} pane marks", [p.get("mark_class") for p in iw.get("panes", [])],
                [p.mark_class for p in w.panes], w.source.xpath)
        r.check("worksheet", f"{w.name} encodings",
                [[(e["channel"], e["column"]) for e in p.get("encodings", [])] for p in iw.get("panes", [])],
                [[(e.channel, e.field.raw if e.field else None) for e in p.encodings] for p in w.panes],
                w.source.xpath)
        r.check("worksheet", f"{w.name} filter columns", [f["column"] for f in iw.get("filters", [])],
                [f.field.raw for f in w.filters], w.source.xpath)
        gaps = []
        if w.title:
            gaps.append(f"title {w.title.text!r}")
        if any(p.tooltip for p in w.panes):
            gaps.append("customized tooltip")
        if any(p.label for p in w.panes):
            gaps.append("customized label")
        if w.sorts:
            gaps.append(f"{len(w.sorts)} sort(s)")
        if w.slices:
            gaps.append(f"{len(w.slices)} slice fields")
        if w.style.formats or w.style.encodings:
            gaps.append(f"{len(w.style.formats)} worksheet style formats + {len(w.style.encodings)} "
                        "style encodings (palettes/map extents)")
        if any(p.x_axis_field or p.y_axis_field for p in w.panes):
            gaps.append("pane-to-axis binding (x-axis-name)")
        if gaps:
            r.add("gap", "worksheet", w.name, "not in inventory: " + "; ".join(gaps), w.source.xpath)

    # --- datasources
    inv_ds = {d["id"]: d for d in inv.get("data_sources", [])}
    for ds in wb.datasources:
        ids = inv_ds.get(ds.datasource_id)
        if not ids:
            r.add("mismatch", "datasource", ds.datasource_id, "missing from inventory", ds.source.xpath)
            continue
        inv_tables = {t["name"]: t for t in ids.get("tables", [])}
        r.check("datasource", f"{ds.datasource_id} tables", sorted(inv_tables), sorted(t.name for t in ds.tables))
        for t in ds.tables:
            it = inv_tables.get(t.name)
            if it:
                r.check("table", f"{t.name} columns",
                        [(c["name"], c["datatype"], int(c["ordinal"])) for c in it["columns"]],
                        [(c.name, c.datatype, c.ordinal) for c in t.columns], t.source.xpath)
        inv_conn_files = [c.get("filename") for c in ids.get("connections", [])]
        for t in ds.tables:
            if t.declared_location and t.name not in inv_conn_files:
                r.add("note", "datasource", f"{t.name} location",
                      f"inventory connections list only {inv_conn_files}; {t.name} shares the same named "
                      f"connection, so its declared location is {t.declared_location}", t.source.xpath)
        inv_calcs = {c["name"]: c for c in ids.get("calculated_fields", [])}
        for c in ds.calculations:
            ic = inv_calcs.get(c.field)
            if not ic:
                r.add("mismatch", "calculation", c.field, "missing from inventory", c.source.xpath)
                continue
            r.check("calculation", f"{c.caption or c.field} formula", ic.get("formula"), c.formula, c.source.xpath)
            for b in c.bins:
                ib = next((x for x in ic.get("bins", []) if strip_quotes(x["value"]) == b.value), None)
                inv_members = [strip_quotes(m) for m in ib["members"]] if ib else None
                r.check("calculation", f"{c.field} bin {b.value!r} members (exact code points, n={len(b.members)})",
                        inv_members, b.members, c.source.xpath)
        for p in wb.parameters:
            if p.name in inv_calcs and ds.is_parameters:
                r.add("note", "parameter", p.caption or p.name,
                      "inventory lists the parameter as a calculated field too; IR models it once as a Parameter",
                      p.source.xpath)
        for i, rel in enumerate(ds.relationships):
            irel = (ids.get("relationships") or [None] * (i + 1))[i]
            r.check("relationship", f"{rel.left_field}={rel.right_field}",
                    (irel or {}).get("left_field"), rel.left_field, rel.source.xpath)
        captioned = [f.name for f in ds.fields if f.caption or f.semantic_role or f.role]
        if captioned:
            r.add("gap", "datasource", f"{ds.datasource_id} field metadata",
                  f"captions/roles/semantic roles for {len(captioned)} fields not in inventory", ds.source.xpath)
        if ds.extract:
            r.add("gap", "datasource", f"{ds.datasource_id} extract",
                  f"extract enabled={ds.extract.enabled} ({ds.extract.dbname}) not in inventory",
                  ds.extract.source.xpath)
        if ds.action_groups:
            r.add("gap", "datasource", f"{ds.datasource_id} action groups",
                  f"{[g.name for g in ds.action_groups]} (hidden fields that carry action filters) not in inventory",
                  ds.source.xpath)

    # --- parameters
    inv_params = {p["field"]: p for p in inv.get("parameters", [])}
    for p in wb.parameters:
        ip = inv_params.get(p.name)
        if ip:
            r.check("parameter", f"{p.caption} values", [strip_quotes(v) for v in ip["values"]],
                    [m.value for m in p.members], p.source.xpath)
            r.check("parameter", f"{p.caption} default", strip_quotes(ip.get("default")), p.current_value,
                    p.source.xpath)

    # --- shared filters
    if wb.shared_filters and "shared_filters" not in inv:
        r.add("gap", "filters", "shared-view filters",
              f"{len(wb.shared_filters)} datasource-scoped filters behind the sidebar controls are not in the "
              f"inventory: {[f.field.instance for f in wb.shared_filters]}", wb.shared_filters[0].source.xpath)
        for f in wb.shared_filters:
            if f.range:
                r.add("gap", "filters", f"{f.field.instance} saved range", f"{f.range}", f.source.xpath)

    # --- actions
    inv_actions = {a["name"]: a for a in inv.get("actions", [])}
    for a in wb.actions:
        ia = inv_actions.get(a.name)
        if not ia:
            r.add("mismatch", "action", a.name, "missing from inventory", a.source.xpath)
            continue
        r.check("action", f"{a.caption} source/trigger",
                (ia.get("source_worksheet"), ia.get("trigger"), ia.get("auto_clear")),
                (a.source_worksheet, a.activation, "true" if a.auto_clear else "false"), a.source.xpath)
        r.add("gap", "action", f"{a.caption} targets",
              f"command={a.command}, target={a.target_dashboard}, field_mapping={a.field_mapping}; effective "
              f"targets {[(t.worksheet, t.level) for t in a.effective_targets]} not in inventory", a.source.xpath)

    # --- datagraph bindings
    for b in wb.dynamic_bindings:
        r.add("gap", "datagraph", f"{b.worksheet} {b.kind}",
              f"{b.target_field.instance if b.target_field else '?'} is bound to "
              f"{b.bound_to.raw if b.bound_to else '?'} (not in inventory)", b.target_node.xpath)

    summary: dict[str, int] = {}
    for f in r.findings:
        summary[f["status"]] = summary.get(f["status"], 0) + 1
    return {"summary": summary, "findings": r.findings}


def render_markdown(report: dict) -> str:
    lines = ["# Inventory vs TWB XML audit", "",
             "Summary: " + ", ".join(f"{k}={v}" for k, v in sorted(report["summary"].items())), ""]
    for status in ("mismatch", "gap", "note", "match"):
        rows = [f for f in report["findings"] if f["status"] == status]
        if not rows:
            continue
        lines += [f"## {status.title()} ({len(rows)})", "", "| Area | Subject | Detail | XML evidence |",
                  "|---|---|---|---|"]
        for f in rows:
            detail = str(f["detail"]).replace("|", "\\|").replace("\n", " ")
            if len(detail) > 300:
                detail = detail[:300] + "…"
            lines.append(f"| {f['area']} | {f['subject']} | {detail} | `{f['evidence'] or ''}` |")
        lines.append("")
    return "\n".join(lines)
