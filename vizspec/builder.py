"""Build ChartSpecs from Phase 1 worksheet metadata + Phase 3 Query Objects.

Chart-type resolution, in order:

1. the worksheet's query is unsupported                     -> ``unresolved``
2. every pane has an explicit Tableau mark class            -> that class (``explicit``)
3. ``Automatic`` marks: structural rules over the shelves   -> ``inferred`` with evidence:
   a. Tableau-generated latitude/longitude on the shelves   -> filled/symbol map  (medium)
   b. Measure Names + Measure Values on text, no dimension  -> KPI row             (high)
      ... with dimensions                                    -> table               (high)
   c. continuous date on one shelf, measure(s) on the other -> line                (high)
   d. one discrete dimension vs measure(s)                   -> bar                 (high)
   e. measures on both shelves, no dimension                 -> scatter             (medium)
   f. discrete fields only, with a text encoding             -> table               (medium)
4. otherwise                                                 -> ``unresolved``

Nothing here mentions a particular workbook: every decision is driven by field roles,
derivations, encodings and style rules.
"""
from __future__ import annotations

import re
from typing import Optional

from compiler.query_schema import QueryDocument, QueryObject, SqlDocument
from extractor.parse_workbook import parse_field_ref
from extractor.schema import FieldRef, FormattedText, Pane, Workbook, Worksheet

from .schema import (
    CHARTSPEC_VERSION, Appearance, AxisTitleSpec, ChartSpec, ChartSpecDocument, ColorSpec, FieldBinding, GeoSpec,
    Inference, MarkInfo, MeasureBinding, NumberFormat, SpecDiagnostic, TextSegment, TextStyle, TitleSpec,
)

GENERATOR = "twb-migrator/vizspec 0.5.0"
MEASURE_CODES = {"avg", "sum", "cnt", "ctd", "min", "max", "med", "usr", "attr", "stdev", "stdevp", "var", "varp"}
TEMPORAL_CODES = {"tyr", "tqr", "tmn", "twk", "tdy", "thr", "tmi", "yr", "qr", "mn", "wk", "dy", "hr"}
EXPLICIT_KINDS = {"bar": "bar", "line": "line", "text": "table", "circle": "scatter", "shape": "scatter",
                  "map": "filled_map", "multipolygon": "filled_map", "polygon": "filled_map"}
ALIGN = {"0": "left", "1": "center", "2": "right"}  # Tableau run attribute fontalignment
PLACEHOLDER = re.compile(r"<(\[(?:[^\]]|\]\])*\](?:\.\[(?:[^\]]|\]\])*\])*)>")
LINE_BREAK = "Æ\n"  # Tableau formatted-text paragraph separator ('Æ' + newline)

FALLBACK_FONT = ("Font family: the TWB uses Tableau's own fonts, which are not available in the browser; "
                 "the renderer uses the system sans-serif font.")


class _Ctx:
    def __init__(self, wb: Workbook, sdoc: Optional[SqlDocument]):
        self.wb = wb
        self.params = {p.parameter_id: p for p in wb.parameters}
        self.runtime = {}
        if sdoc is not None:
            for p in sdoc.parameters:
                if p.kind == "tableau_parameter":
                    self.runtime[p.owner] = p.name
        self.bindings = [b for b in wb.dynamic_bindings if b.kind == "axis_title"]


# --------------------------------------------------------------------------
def build_chart_specs(wb: Workbook, qdoc: QueryDocument, sdoc: Optional[SqlDocument] = None) -> ChartSpecDocument:
    ctx = _Ctx(wb, sdoc)
    q_by_ws = {q.worksheet_name: q for q in qdoc.queries}
    specs = [_spec(ws, q_by_ws.get(ws.name), ctx) for ws in wb.worksheets]
    return ChartSpecDocument(generator=GENERATOR, source=wb.source, specs=specs)


def _role(ref: FieldRef) -> str:
    if ref.special in ("measure_names", "measure_values", "generated_geo"):
        return ref.special
    if ref.datasource == "Parameters":
        return "parameter"
    if ref.derivation_code in MEASURE_CODES:
        return "measure"
    return "dimension"


def _spec(ws: Worksheet, q: Optional[QueryObject], ctx: _Ctx) -> ChartSpec:
    diags: list[SpecDiagnostic] = []
    fallbacks: list[str] = [FALLBACK_FONT]
    ws_id = ws.uuid or f"name:{ws.name}"
    fi2col: dict[str, str] = {}
    dims, meas = {}, {}
    dtypes: dict[str, Optional[str]] = {}
    if q is not None:
        dims = {d.field_instance: d for d in q.dimensions}
        meas = {m.field_instance: m for m in q.measures}
        fi2col = {**{k: d.output_name for k, d in dims.items()}, **{k: m.output_name for k, m in meas.items()}}
        dtypes = {f.key: f.datatype for f in q.field_dependencies}

    marks = [MarkInfo(pane_id=p.pane_id, tableau_mark_class=p.mark_class,
                      axis_column=fi2col.get(p.x_axis_field.raw) if p.x_axis_field else
                      (fi2col.get(p.y_axis_field.raw) if p.y_axis_field else None)) for p in ws.panes]
    title = _title(ws, q, fi2col, ctx, fallbacks)
    refs = {"worksheet": ws.source, **{f"pane:{p.pane_id or i}": p.source for i, p in enumerate(ws.panes)}}
    if ws.title is not None:
        refs["title"] = ws.title.source
    base = dict(worksheet_id=ws_id, worksheet_name=ws.name, query_id=q.query_id if q else None, marks=marks,
                title=title, source_refs=refs)

    if q is None:
        return ChartSpec(kind="unresolved", layout="none", inference=Inference(
            resolution="unresolved", confidence="none", rule="no_query",
            evidence=["No Phase 3 query exists for this worksheet."]), fallbacks=fallbacks, diagnostics=diags, **base)
    if q.validation.status == "unsupported":
        return ChartSpec(kind="unresolved", layout="none", inference=Inference(
            resolution="unresolved", confidence="none", rule="query_unsupported",
            evidence=[f"Phase 3: {u}" for u in q.unsupported],
            caveats=["Nothing is drawn: the data this worksheet needs cannot be reproduced."]),
            fallbacks=fallbacks, diagnostics=diags, **base)

    rows = [(r, _role(r)) for r in ws.rows.fields]
    cols = [(r, _role(r)) for r in ws.cols.fields]
    enc = [(p, e) for p in ws.panes for e in p.encodings]

    def is_temporal(ref: FieldRef) -> bool:
        d = dims.get(ref.raw)
        dt = dtypes.get(d.base_field) if d else None
        return (ref.derivation_code in TEMPORAL_CODES) or dt in ("date", "datetime")

    explicit = sorted({p.mark_class for p in ws.panes if p.mark_class and p.mark_class != "Automatic"})
    automatic = any(p.mark_class in (None, "Automatic") for p in ws.panes)
    evidence = [f"Mark class per pane: {[p.mark_class for p in ws.panes]}",
                f"Rows: {_describe(rows, dims, meas)}", f"Columns: {_describe(cols, dims, meas)}"]
    caveats: list[str] = []
    kind, rule, confidence, resolution = "unresolved", "no_rule_matched", "none", "unresolved"
    orientation, layout = None, "single"
    cat_ref: Optional[FieldRef] = None
    value_refs: list[FieldRef] = []

    has = lambda shelf, role: [r for r, k in shelf if k == role]  # noqa: E731
    r_dims, c_dims = has(rows, "dimension"), has(cols, "dimension")
    r_meas, c_meas = has(rows, "measure"), has(cols, "measure")
    geo = has(rows, "generated_geo") + has(cols, "generated_geo")
    mn = has(rows, "measure_names") + has(cols, "measure_names")
    text_mv = any(e.channel == "text" and e.field is not None and e.field.special == "measure_values" for _, e in enc)
    text_any = any(e.channel == "text" for _, e in enc)
    all_dims = r_dims + c_dims

    if explicit and not automatic:
        resolution, confidence = "explicit", "explicit"
        if len(explicit) > 1:
            rule = "explicit_mixed_marks"
            caveats.append(f"Panes use different mark classes {explicit}; only one chart kind can be drawn.")
            kind = "unresolved"
        else:
            kind = EXPLICIT_KINDS.get(explicit[0].lower(), "unresolved")
            rule = f"explicit_mark_{explicit[0].lower()}"
            if kind == "unresolved":
                caveats.append(f"Mark class {explicit[0]!r} has no renderer yet.")
            if kind == "table" and mn and not all_dims:
                kind, layout = "kpi", "kpi_row"
            if kind == "scatter" and geo:
                kind = "symbol_map"
            if kind in ("bar", "line"):
                found = _category_vs_measures(r_dims, c_dims, r_meas, c_meas)
                if found is None:
                    kind, rule = "unresolved", f"explicit_{kind}_unsupported_shelves"
                    caveats.append("Explicit mark, but the shelves are not one dimension against measure(s).")
                else:
                    cat_ref, value_refs, orientation = found
                    if len(value_refs) > 1:
                        layout = "facet_columns" if orientation == "horizontal" else "facet_rows"
            elif kind == "scatter":
                value_refs = c_meas[:1] + r_meas[:1]
    elif geo:
        resolution = "inferred"
        geometry = any(e.channel == "geometry" for _, e in enc)
        kind = "filled_map" if geometry else "symbol_map"
        rule, confidence = ("automatic_generated_geometry" if geometry else "automatic_generated_coordinates"), "medium"
        evidence.append(f"Tableau-generated geography on the shelves: {sorted({r.instance for r in geo})}")
        if geometry:
            evidence.append("The marks card carries a Geometry (generated) encoding.")
        caveats.append("Tableau could draw this as a filled map or a symbol map; the choice is inferred and must be "
                       "confirmed against a Tableau rendering.")
    elif mn and text_mv:
        resolution, confidence = "inferred", "high"
        if not all_dims:
            kind, rule, layout = "kpi", "automatic_measure_values_text", "kpi_row"
            evidence.append("Measure Names on a shelf, Measure Values on Text, no dimension: one text mark per measure.")
        else:
            kind, rule = "table", "automatic_measure_values_table"
            evidence.append("Measure Names with dimensions and Measure Values on Text: a text table.")
    elif (len(r_dims) == 1 and not c_dims and c_meas and not r_meas and r_dims[0].role_type == "quantitative"
          and is_temporal(r_dims[0])) or (len(c_dims) == 1 and not r_dims and r_meas and not c_meas
                                           and c_dims[0].role_type == "quantitative" and is_temporal(c_dims[0])):
        resolution, confidence, kind, rule = "inferred", "high", "line", "automatic_continuous_date"
        if c_dims:
            cat_ref, value_refs, orientation = c_dims[0], r_meas, "vertical"
        else:
            cat_ref, value_refs, orientation = r_dims[0], c_meas, "horizontal"
        evidence.append("A continuous date is on one shelf and a measure on the other; Tableau's Automatic mark "
                        "draws a line for this structure.")
    elif _category_vs_measures(r_dims, c_dims, r_meas, c_meas) is not None:
        resolution, confidence, kind, rule = "inferred", "high", "bar", "automatic_dimension_vs_measure"
        cat_ref, value_refs, orientation = _category_vs_measures(r_dims, c_dims, r_meas, c_meas)
        evidence.append("One discrete dimension against a measure axis; Tableau's Automatic mark draws bars for this "
                        "structure.")
        if len(value_refs) > 1:
            layout = "facet_columns" if orientation == "horizontal" else "facet_rows"
            caveats.append(f"{len(value_refs)} measures share the shelf ('+'): Tableau draws one pane per measure, "
                           "rendered here as side-by-side panels sharing the category axis.")
    elif r_meas and c_meas and not all_dims:
        resolution, confidence, kind, rule = "inferred", "medium", "scatter", "automatic_measure_vs_measure"
        value_refs = c_meas[:1] + r_meas[:1]
        evidence.append("Measures on both shelves and no dimension: a single point per mark.")
    elif all_dims and not (r_meas or c_meas) and text_any:
        resolution, confidence, kind, rule = "inferred", "medium", "table", "automatic_discrete_text"
        evidence.append("Only discrete fields on the shelves with a text encoding.")
    else:
        caveats.append("The shelf structure matches no rule the renderer knows; nothing is guessed.")

    pane_for = _pane_index(ws)
    palettes = _palettes(ws)
    formats = _formats(ws)
    measures: list[MeasureBinding] = []
    category: Optional[FieldBinding] = None
    geo_spec: Optional[GeoSpec] = None
    table_columns: list[str] = []

    if kind in ("bar", "line", "scatter") and q is not None:
        if cat_ref is not None:
            d = dims.get(cat_ref.raw)
            if d is None:
                kind, rule = "unresolved", "category_not_in_query"
            else:
                category = FieldBinding(column=d.output_name, caption=d.caption, field_instance=d.field_instance,
                                        temporal=is_temporal(cat_ref), continuous=cat_ref.role_type == "quantitative",
                                        axis_title=_axis_title(ws, cat_ref.raw, d.caption, ctx, q))
        for ref in value_refs:
            m = meas.get(ref.raw)
            if m is None:
                diags.append(SpecDiagnostic(code="MEASURE_NOT_IN_QUERY", severity="error",
                                            message=f"{ref.raw} is on a shelf but not in the query result."))
                continue
            measures.append(_measure(ws, m, pane_for, palettes, formats, fi2col, "value", ctx, q, fallbacks))
    elif kind == "kpi":
        order = q.measure_names or []
        by_col = {m.output_name: m for m in q.measures}
        mv_fmt = formats.get("measure_values")
        for e in sorted(order, key=lambda x: x.order):
            m = by_col.get(e.output_name)
            if m is not None:
                b = _measure(ws, m, pane_for, palettes, formats, fi2col, "value", ctx, q, fallbacks)
                if b.format is None and mv_fmt is not None:
                    b.format = mv_fmt
                measures.append(b)
    elif kind in ("filled_map", "symbol_map"):
        cs = next((c for c in q.client_side if c.kind == "geocode"), None)
        if cs is None:
            kind, rule = "unresolved", "map_without_geographic_dimension"
        else:
            d = next((x for x in q.dimensions if x.output_name == cs.output_column), None)
            category = FieldBinding(column=cs.output_column, caption=d.caption if d else cs.output_column,
                                    field_instance=d.field_instance if d else "", semantic_role=cs.semantic_role)
            geo_spec = GeoSpec(column=cs.output_column, semantic_role=cs.semantic_role,
                               geometry="Tableau-generated (not stored in the TWB); the renderer must supply shapes",
                               matching="exact match of the column's values to the shape names; unmatched names "
                                        "are reported")
            color_fields = {e.field.raw for _, e in enc if e.channel == "color" and e.field is not None}
            for m in q.measures:
                if m.hidden:
                    continue
                role = "color" if m.field_instance in color_fields else "tooltip"
                measures.append(_measure(ws, m, pane_for, palettes, formats, fi2col, role, ctx, q, fallbacks))
            diags.append(SpecDiagnostic(code="MAP_GEOMETRY_CLIENT_SIDE", severity="warning",
                                        message="Shapes are not part of the workbook; names must be matched to a "
                                                "geography source by the renderer."))
    elif kind == "table":
        table_columns = [c.name for c in q.output_schema if not c.hidden]

    if kind == "unresolved" and resolution != "unresolved":
        resolution, confidence = "unresolved", "none"
    if kind in ("bar", "line", "scatter") and not measures:
        kind, resolution, confidence, rule = "unresolved", "unresolved", "none", "no_measure_bound"
    for b in measures:
        if b.format is None:
            fallbacks.append(f"No number format stored for {b.caption}: renderer default formatting.")
        if b.color.mode == "default" and kind not in ("kpi", "table"):
            fallbacks.append(f"No colour stored for {b.caption}: renderer default palette.")

    return ChartSpec(
        kind=kind, layout=layout if kind not in ("unresolved", "table") else ("none" if kind == "unresolved" else
                                                                               "single"),
        orientation=orientation if kind in ("bar", "line") else None,
        inference=Inference(resolution=resolution, confidence=confidence, rule=rule, evidence=evidence,
                            caveats=caveats),
        category=category, measures=measures, table_columns=table_columns, geo=geo_spec,
        tooltip=_tooltip(ws, fi2col, ctx, diags), appearance=_appearance(ws), fallbacks=_dedupe(fallbacks),
        diagnostics=diags, **base)


# --------------------------------------------------------------------------
def _category_vs_measures(r_dims, c_dims, r_meas, c_meas):
    """(category ref, measure refs, orientation) for 'one dimension on one shelf, measures on the other'."""
    if len(r_dims) == 1 and not c_dims and c_meas and not r_meas:
        return r_dims[0], c_meas, "horizontal"
    if len(c_dims) == 1 and not r_dims and r_meas and not c_meas:
        return c_dims[0], r_meas, "vertical"
    return None


def _describe(shelf, dims, meas) -> str:
    out = []
    for r, k in shelf:
        cap = (dims.get(r.raw).caption if r.raw in dims else meas.get(r.raw).caption if r.raw in meas else r.instance)
        cont = " continuous" if r.role_type == "quantitative" and k == "dimension" else ""
        out.append(f"{k}{cont} {cap}")
    return ", ".join(out) or "(empty)"


def _dedupe(xs):
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _pane_index(ws: Worksheet) -> dict[str, Pane]:
    idx = {}
    for p in ws.panes:
        for f in (p.x_axis_field, p.y_axis_field):
            if f is not None:
                idx[f.raw] = p
    return idx


def _palettes(ws: Worksheet) -> dict[str, list[str]]:
    out = {}
    for e in ws.style.encodings:
        if e.element == "mark" and e.attributes.get("attr") == "color" and e.palette and e.attributes.get("field"):
            out[e.attributes["field"]] = list(e.palette.get("colors") or [])
    return out


def parse_number_format(raw: str, source: str) -> NumberFormat:
    pos = raw.split(";")[0]
    if pos[:1] in ("n", "p", "c", "e", "*"):
        kind, body = pos[0], pos[1:]
    else:
        kind, body = "n", pos
    m = re.search(r"[#0][#0,]*(?:\.[#0]+)?", body)
    if not m:
        return NumberFormat(raw=raw, source=source)
    core = m.group(0)
    decimals = len(core.split(".")[1]) if "." in core else 0
    prefix = body[:m.start()].replace('"', "")
    suffix = body[m.end():].replace('"', "")
    percent = kind == "p" or "%" in suffix
    return NumberFormat(raw=raw, decimals=decimals, thousands="," in core, percent=percent,
                        prefix=prefix, suffix=suffix.replace("%", "") if percent else suffix, source=source)


def _formats(ws: Worksheet) -> dict[str, NumberFormat]:
    out = {}
    for f in ws.style.formats:
        fld = f.qualifiers.get("field")
        if f.element == "cell" and f.attr == "text-format" and fld and f.value:
            nf = parse_number_format(f.value, "worksheet style: cell text-format")
            ref = parse_field_ref(fld)
            out["measure_values" if ref.special == "measure_values" else fld] = nf
    return out


def _measure(ws, m, pane_for, palettes, formats, fi2col, role, ctx, q, fallbacks) -> MeasureBinding:
    pane = pane_for.get(m.field_instance) or (ws.panes[0] if len(ws.panes) == 1 else None)
    color = ColorSpec(mode="default", source="none stored")
    col = fi2col.get(m.field_instance)
    for p in ([pane] if pane else []) + [x for x in ws.panes if x is not pane]:
        enc = next((e for e in p.encodings if e.channel == "color" and e.field is not None
                    and e.field.raw == m.field_instance), None)
        if enc is not None:
            pal = palettes.get(m.field_instance)
            color = ColorSpec(mode="sequential", colors=pal or [], column=col,
                              source="worksheet style: custom palette" if pal else "colour encoding without palette")
            if not pal:
                fallbacks.append(f"Colour scale for {m.caption} has no stored palette: renderer default sequential "
                                 "palette.")
            break
    if color.mode == "default" and pane is not None:
        mc = next((f.value for f in pane.style.formats if f.element == "mark" and f.attr == "mark-color"), None)
        if mc:
            color = ColorSpec(mode="fixed", colors=[mc], source="pane style: mark-color")
    labels = pane is not None and any(f.element == "mark" and f.attr == "mark-labels-show" and f.value == "true"
                                      for f in pane.style.formats)
    return MeasureBinding(column=m.output_name, caption=m.caption, field_instance=m.field_instance,
                          aggregation=m.aggregation, role=role, format=formats.get(m.field_instance), color=color,
                          labels=labels, axis_title=_axis_title(ws, m.field_instance, m.caption, ctx, q))


def _axis_title(ws, field_instance, caption, ctx: _Ctx, q) -> AxisTitleSpec:
    bound = next((b for b in ctx.bindings if b.worksheet == ws.name and b.target_field is not None
                  and b.target_field.raw == field_instance), None)
    if bound is not None and bound.bound_to is not None:
        return AxisTitleSpec(visible=True, segments=[_param_segment(bound.bound_to.raw, ctx)],
                             source="datagraph: axis title bound to a parameter")
    stored = next((f for f in ws.style.formats if f.element == "axis" and f.attr == "title"
                   and f.qualifiers.get("field") == field_instance), None)
    if stored is not None:
        if not stored.value:
            return AxisTitleSpec(visible=False, source="worksheet style: axis title set to empty")
        return AxisTitleSpec(visible=True, segments=[TextSegment(text=stored.value)], source="worksheet style: axis title")
    return AxisTitleSpec(visible=True, segments=[TextSegment(text=caption)],
                         source="default: field caption (Tableau's default axis title)")


def _param_segment(raw: str, ctx: _Ctx) -> TextSegment:
    p = ctx.params.get(raw)
    return TextSegment(parameter_id=raw, runtime_parameter=ctx.runtime.get(raw),
                       default=p.current_value if p else None, field_instance=raw)


def _segments(text: str, fi2col, ctx: _Ctx, ws_name: str, diags: Optional[list] = None) -> list[TextSegment]:
    text = text.replace(LINE_BREAK, "\n").replace("<Sheet Name>", ws_name)
    out: list[TextSegment] = []
    pos = 0
    for m in PLACEHOLDER.finditer(text):
        if m.start() > pos:
            out.append(TextSegment(text=text[pos:m.start()]))
        raw = m.group(1)
        ref = parse_field_ref(raw)
        if ref.datasource == "Parameters":
            out.append(_param_segment(raw, ctx))
        elif raw in fi2col:
            out.append(TextSegment(column=fi2col[raw], field_instance=raw))
        else:
            out.append(TextSegment(text=f"<{ref.instance}>", field_instance=raw))
            if diags is not None:
                diags.append(SpecDiagnostic(code="PLACEHOLDER_NOT_IN_RESULT", severity="warning",
                                            message=f"Placeholder {raw} is not a column of the query result; "
                                                    "shown literally."))
        pos = m.end()
    if pos < len(text):
        out.append(TextSegment(text=text[pos:]))
    return out


def _style(ft: FormattedText) -> TextStyle:
    a = ft.runs[0].attributes if ft.runs else {}
    size = a.get("fontsize")
    return TextStyle(bold=(a.get("bold") == "true") if "bold" in a else None,
                     italic=(a.get("italic") == "true") if "italic" in a else None,
                     align=ALIGN.get(a.get("fontalignment", "")), font_size_pt=float(size) if size else None,
                     color=a.get("fontcolor"), font_family=a.get("fontname"))


def _title(ws: Worksheet, q, fi2col, ctx: _Ctx, fallbacks: list) -> TitleSpec:
    if ws.title is not None:
        segs = _segments(ws.title.text, fi2col, ctx, ws.name)
        style = _style(ws.title)
        if style.font_size_pt is None:
            fallbacks.append("Title font size is not stored in the TWB: renderer default size.")
        return TitleSpec(segments=segs, style=style, dynamic=any(s.parameter_id or s.column for s in segs),
                         source="worksheet title (formatted text)")
    fallbacks.append("No custom title stored: the sheet name is shown, as Tableau does by default, in the "
                     "renderer's default style.")
    return TitleSpec(segments=[TextSegment(text=ws.name)], source="default: worksheet name")


def _tooltip(ws: Worksheet, fi2col, ctx: _Ctx, diags: list) -> Optional[list[TextSegment]]:
    p = next((p for p in ws.panes if p.tooltip is not None), None)
    if p is None:
        return None
    return _segments(p.tooltip.text, fi2col, ctx, ws.name, diags)


def _off(formats, element) -> Optional[bool]:
    fs = [f for f in formats if f.element == element and not f.qualifiers.get("field")]
    if not fs:
        return None
    if any((f.attr == "stroke-size" and f.value == "0") or (f.attr == "line-visibility" and f.value == "off")
           for f in fs):
        return False
    return None


def _appearance(ws: Worksheet) -> Appearance:
    f = ws.style.formats
    a = Appearance(
        background_color=next((x.value for x in f if x.element == "table" and x.attr == "background-color"), None),
        text_color=next((x.value for x in f if x.element == "worksheet" and x.attr == "color"), None),
        gridlines=_off(f, "gridline"), zero_line=_off(f, "zeroline"), axis_line=_off(f, "axis"))
    for x in f:
        if x.element == "label" and x.attr == "display" and x.value == "false":
            a.header_visible = False
    for p in ws.panes:
        mc = next((x.value for x in p.style.formats if x.element == "mark" and x.attr == "mark-color"), None)
        if mc and a.mark_color is None:
            a.mark_color = mc
        if p.label is not None and p.label.runs:
            r0 = p.label.runs[0].attributes
            if r0.get("fontsize"):
                a.value_font_size_pt = float(r0["fontsize"])
            if "bold" in r0:
                a.value_bold = r0["bold"] == "true"
    return a


__all__ = ["build_chart_specs", "parse_number_format", "CHARTSPEC_VERSION"]
