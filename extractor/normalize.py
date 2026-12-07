"""Assemble the normalized workbook IR, cross-link it, raise flags, write JSON."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from .extract_actions import extract_actions
from .extract_dashboard import extract_dashboards
from .extract_datagraph import extract_datagraph
from .extract_datasources import extract_datasources, extract_shared_filters
from .extract_worksheets import extract_worksheets
from .parse_workbook import TwbDocument, load_twb, parse_field_ref
from .schema import SCHEMA_VERSION, Flag, Workbook

GENERATOR = "twb-migrator/extractor 0.1.0"
WHITESPACE_ODDITIES = {" ": "NO-BREAK SPACE", " ": "THIN SPACE", "​": "ZERO WIDTH SPACE",
                       "\t": "TAB", "　": "IDEOGRAPHIC SPACE"}


def build_workbook(path: str | Path) -> Workbook:
    doc = load_twb(path)
    datasources, parameters = extract_datasources(doc)
    shared_filters = extract_shared_filters(doc)
    worksheets, unsupported = extract_worksheets(doc)
    dashboards, dash_unsupported = extract_dashboards(doc, {w.name for w in worksheets})
    unsupported += dash_unsupported
    actions = extract_actions(doc, worksheets, datasources)
    bindings, graph_unsupported = extract_datagraph(doc)
    unsupported += graph_unsupported
    flags: list[Flag] = []

    _link_controls(dashboards, worksheets, shared_filters, parameters, flags)
    _flag_data(doc, datasources, flags)
    _flag_worksheets(worksheets, datasources, bindings, flags)
    _flag_actions(actions, flags)

    zones = [z for d in dashboards for z in d.zones.values()]
    counts: dict[str, int] = {
        "dashboards": len(dashboards), "worksheets": len(worksheets), "dashboard_zones": len(zones),
        "actions": len(actions), "datasources": len(datasources),
        "physical_tables": sum(len(d.tables) for d in datasources), "parameters": len(parameters),
        "calculations": sum(len(d.calculations) for d in datasources), "shared_filters": len(shared_filters),
        "worksheet_filters": sum(len(w.filters) for w in worksheets),
        "dynamic_bindings": len(bindings),
    }
    for role, n in sorted(Counter(z.role for z in zones).items()):
        counts[f"zones_role_{role}"] = n

    return Workbook(schema_version=SCHEMA_VERSION, generator=GENERATOR, source=doc.source_file(),
                    dashboards=dashboards, worksheets=worksheets, datasources=datasources,
                    parameters=parameters, shared_filters=shared_filters, actions=actions,
                    dynamic_bindings=bindings, flags=flags, unsupported=unsupported, counts=counts)


# --------------------------------------------------------------------------
def _link_controls(dashboards, worksheets, shared_filters, parameters, flags):
    by_sheet = {w.name: w for w in worksheets}
    for d in dashboards:
        for z in d.zones.values():
            if z.role == "filter_control" and z.control_field:
                match = next((f for f in shared_filters if f.field.raw == z.control_field.raw), None)
                if match is None and z.control_sheet in by_sheet:
                    match = next((f for f in by_sheet[z.control_sheet].filters
                                  if f.field.raw == z.control_field.raw), None)
                if match:
                    z.linked_filter_id = match.filter_id
                    z.linked_filter_scope = match.scope
                else:
                    flags.append(Flag(code="CONTROL_UNLINKED", severity="warning", subject=f"zone:{z.zone_id}",
                                      message=f"No filter definition found for control field {z.control_field.raw}",
                                      source=z.source))
            elif z.role == "parameter_control" and z.control_field:
                p = next((p for p in parameters if p.parameter_id == z.control_field.raw), None)
                if p:
                    z.linked_parameter_id = p.parameter_id
                else:
                    flags.append(Flag(code="CONTROL_UNLINKED", severity="warning", subject=f"zone:{z.zone_id}",
                                      message=f"Unknown parameter {z.control_field.raw}", source=z.source))


def _flag_data(doc: TwbDocument, datasources, flags):
    for ds in datasources:
        for t in ds.tables:
            if t.data_availability == "not_embedded":
                flags.append(Flag(code="DATA_NOT_EMBEDDED", severity="blocker", subject=f"table:{t.name}",
                                  message=f"Row data for '{t.name}' is not in the .twb (declared at {t.declared_location}). "
                                          "Queries cannot run until the file is supplied.", source=t.source))
            loc = t.text_format.get("locale")
            if loc:
                flags.append(Flag(code="TEXT_FILE_LOCALE", severity="warning", subject=f"table:{t.name}",
                                  message=f"Tableau reads this text file with locale {loc!r} "
                                          f"(separator {t.text_format.get('separator')!r}, charset "
                                          f"{t.text_format.get('character-set')!r}); date/number parsing in the "
                                          "migration must use the same locale.", source=t.source))
        for c in ds.connections:
            if c.directory and (c.directory[1:3] == ":/" or c.directory.startswith(("/", "\\\\"))):
                flags.append(Flag(code="LOCAL_PATH", severity="info", subject=f"connection:{c.name}",
                                  message=f"Connection points to an author-machine path: {c.directory}", source=c.source))
        if ds.extract and ds.extract.enabled:
            flags.append(Flag(code="EXTRACT_NOT_AVAILABLE", severity="warning", subject=f"datasource:{ds.datasource_id}",
                              message=f"Workbook renders from a Tableau extract ({ds.extract.dbname}); the extract file "
                                      "is not inside a .twb.", source=ds.extract.source))
        if any(f.profiling_hints for f in ds.fields):
            flags.append(Flag(code="PROFILING_HINTS_ONLY", severity="info", subject=f"datasource:{ds.datasource_id}",
                              message="approx_distinct_count values come from extract metadata; they are hints, "
                                      "not validated data.", source=ds.source))
        sem = {f.name: f.semantic_role for f in ds.fields}
        for r in ds.relationships:
            flags.append(Flag(code="RELATIONSHIP_NEEDS_VALIDATION", severity="warning",
                              subject=f"relationship:{r.left_field}={r.right_field}",
                              message="Logical relationship; cardinality/null behaviour must be validated "
                                      "against data before choosing equivalent SQL.", source=r.source))
            ls, rs = sem.get(r.left_field or ""), sem.get(r.right_field or "")
            if ls and rs and ls != rs:
                flags.append(Flag(code="SEMANTIC_ROLE_MISMATCH", severity="warning",
                                  subject=f"relationship:{r.left_field}={r.right_field}",
                                  message=f"Join keys carry different geographic roles ({ls} vs {rs}).", source=r.source))
        for c in ds.calculations:
            flags.append(Flag(code="CALCULATION_NOT_PARSED", severity="info", subject=f"calc:{c.caption or c.field}",
                              message=f"{c.calc_class} calculation kept raw; expression compilation is Phase 3.",
                              source=c.source))
            for b in c.bins:
                for m in b.members:
                    odd = [WHITESPACE_ODDITIES[ch] for ch in set(m) if ch in WHITESPACE_ODDITIES]
                    if odd:
                        flags.append(Flag(code="UNUSUAL_WHITESPACE", severity="info",
                                          subject=f"bin:{c.field}:{b.value}",
                                          message=f"Member {m!r} contains {', '.join(sorted(odd))}; match exactly.",
                                          source=c.source))
                variants: dict[str, list[str]] = {}
                for m in b.members:
                    variants.setdefault(m.casefold(), []).append(m)
                clusters = [v for v in variants.values() if len(v) > 1]
                if clusters:
                    flags.append(Flag(code="BIN_CASE_VARIANTS", severity="info", subject=f"bin:{c.field}:{b.value}",
                                      message=f"{len(b.members)} members but {len(variants)} case-insensitively distinct; "
                                              f"Tableau lists each spelling separately, so matching must be "
                                              f"case-sensitive. Variants: {clusters}", source=c.source))
            if c.calc_class == "categorical-bin" and c.base_column:
                base = next((f for f in ds.fields if f.name == c.base_column), None)
                approx = (base.profiling_hints or {}).get("approx_distinct_count") if base else None
                listed = sum(len(b.members) for b in c.bins)
                if approx is not None and approx <= listed:
                    flags.append(Flag(code="BIN_COVERAGE_UNCERTAIN", severity="warning", subject=f"calc:{c.field}",
                                      message=f"Extract metadata estimates ~{approx} distinct {c.base_column} values and "
                                              f"the bins list {listed}. Read literally, nearly every value falls in "
                                              f"{[b.value for b in c.bins]}; approx counts are estimates, so how many "
                                              "values stay ungrouped can only be settled with the data.",
                                      source=c.source))


def _flag_worksheets(worksheets, datasources, bindings, flags):
    param_calcs = {f"[{ds.datasource_id}].{c.field}"
                   for ds in datasources for c in ds.calculations if c.references_parameters}
    bound_axes = {(b.worksheet, b.target_field.raw) for b in bindings
                  if b.kind == "axis_title" and b.target_field}
    for w in worksheets:
        for p in w.panes:
            if not p.mark_resolved:
                flags.append(Flag(code="MARK_TYPE_UNRESOLVED", severity="warning",
                                  subject=f"worksheet:{w.name}:pane:{p.pane_id or 'default'}",
                                  message=f"Mark class '{p.mark_class}': Tableau picks the mark at render time; "
                                          "chart type must be confirmed against a Tableau rendering.", source=p.source))
        refs = [*w.rows.fields, *w.cols.fields, *[e.field for p in w.panes for e in p.encodings if e.field]]
        geo = sorted({r.instance for r in refs if r.special == "generated_geo"})
        if geo:
            flags.append(Flag(code="GENERATED_GEOGRAPHY", severity="warning", subject=f"worksheet:{w.name}",
                              message=f"Uses Tableau-generated geography ({', '.join(geo)}); no coordinates or "
                                      "polygons exist in the workbook. A GeoJSON source is required.", source=w.source))
        if w.title and w.title.field_refs:
            flags.append(Flag(code="DYNAMIC_TITLE", severity="info", subject=f"worksheet:{w.name}",
                              message=f"Title text depends on {', '.join(r.raw for r in w.title.field_refs)}.",
                              source=w.title.source))
        for f in w.style.formats:
            fld = f.qualifiers.get("field")
            if not (f.element == "axis" and f.attr == "title" and fld):
                continue
            if (w.name, fld) in bound_axes:
                b = next(b for b in bindings if b.worksheet == w.name and b.target_field.raw == fld)
                flags.append(Flag(code="DYNAMIC_AXIS_TITLE", severity="info", subject=f"worksheet:{w.name}",
                                  message=f"Axis title for {parse_field_ref(fld).instance} is bound by the datagraph "
                                          f"to {b.bound_to.raw if b.bound_to else '?'}; the stored text "
                                          f"{f.value!r} is a fallback, not the rendered title.", source=f.source))
                continue
            ref = parse_field_ref(fld)
            if f.value and f"[{ref.datasource}].[{ref.field}]" in param_calcs:
                flags.append(Flag(code="STATIC_AXIS_TITLE", severity="info", subject=f"worksheet:{w.name}",
                                  message=f"Axis title is fixed text {f.value!r} although the field depends on a "
                                          "parameter and no datagraph binding exists.", source=f.source))


def _flag_actions(actions, flags):
    for a in actions:
        if a.behavior == "unknown":
            flags.append(Flag(code="ACTION_UNSUPPORTED", severity="warning", subject=f"action:{a.caption}",
                              message=f"Unknown action command {a.command}", source=a.source))
        if not a.effective_targets:
            flags.append(Flag(code="ACTION_NO_TARGETS", severity="warning", subject=f"action:{a.caption}",
                              message="No worksheet filter references this action.", source=a.source))


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def write_outputs(wb: Workbook, out_dir: str | Path) -> dict[str, str]:
    """Write workbook.json (complete IR) plus per-concern split files."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    full = wb.model_dump(mode="json")
    header = {"schema_version": wb.schema_version, "generator": wb.generator, "source": full["source"]}
    files = {
        "workbook.json": full,
        "dashboard.json": {**header, "dashboards": full["dashboards"]},
        "worksheets.json": {**header, "worksheets": full["worksheets"]},
        "data_sources.json": {**header, "datasources": full["datasources"]},
        "calculations.json": {**header, "calculations": [c for d in full["datasources"] for c in d["calculations"]],
                              "parameters": full["parameters"]},
        "filters.json": {**header, "shared_filters": full["shared_filters"],
                         "worksheet_filters": [f for w in full["worksheets"] for f in w["filters"]]},
        "actions.json": {**header, "actions": full["actions"]},
        "diagnostics.json": {**header, "counts": full["counts"], "flags": full["flags"],
                             "unsupported": full["unsupported"]},
    }
    hashes = {}
    for name, payload in files.items():
        text = _dump(payload)
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        hashes[name] = hashlib.sha256(text.encode()).hexdigest()
    (out / "zone_tree.txt").write_text(zone_tree_text(wb), encoding="utf-8", newline="\n")
    (out / "manifest.json").write_text(_dump({**header, "files": hashes}), encoding="utf-8", newline="\n")
    return hashes


def zone_tree_text(wb: Workbook) -> str:
    lines = []
    for d in wb.dashboards:
        lines.append(f"{d.name}  [{d.size.sizing_mode} {d.size.width_px}x{d.size.height_px}px]  "
                     "geometry in raw Tableau units (0..100000)")

        def show(zid: str, prefix: str, last: bool):
            z = d.zones[zid]
            label = z.worksheet or (z.text.text if z.text else None) or \
                (z.control_field.instance if z.control_field else None) or z.container_orientation or ""
            r = z.layout.raw  # raw Tableau units (0..100000); pixels come in Phase 2
            geo = f"x={r.x:<6g} y={r.y:<6g} w={r.w:<6g} h={r.h:<6g}" if r else "no-geometry"
            branch = "└─ " if last else "├─ "
            lines.append(f"{prefix}{branch}#{z.zone_id:<3} {z.role:<18} {label:<26} {geo:<36} {z.source.xpath}")
            for i, c in enumerate(z.children):
                show(c, prefix + ("   " if last else "│  "), i == len(z.children) - 1)

        for i, r in enumerate(d.root_zone_ids):
            show(r, "", i == len(d.root_zone_ids) - 1)
    return "\n".join(lines) + "\n"
