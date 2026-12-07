"""Phase 2: dashboard layout normalization.

Consumes the Phase 1 workbook IR (plus the parsed XML for layout attributes
Phase 1 does not interpret) and produces:

* ``LayoutDocument``    -> dashboard_layout.json   (components + geometry)
* ``LayoutTree``        -> layout_tree.json        (container hierarchy only)
* ``LayoutDiagnostics`` -> layout_diagnostics.json (missing values, overlaps,
                                                     unsupported behaviour)

Coordinate system (from the TWB XSD and the XML itself, never assumed)
-------------------------------------------------------------------------
* ``<zones is-pixels="true">`` => zone x/y/w/h are pixels.
* otherwise => normalized units on a 0..100000 scale relative to the
  dashboard canvas. This is checked against the observed extents.
* pixel geometry needs a reference canvas. Only ``sizing-mode="fixed"``
  provides one; for other modes pixel values stay ``None`` unless the caller
  supplies ``--canvas WxH`` (recorded as ``reference_source="user-supplied"``).

Floating vs tiled
-----------------
The TWB schema has no "floating" attribute. Tableau stores the tiled layout
as a single top-level ``layout-basic`` container; floating objects are the
other top-level zones. Zones nested in a container are tiled by it. Because
the top-level rule is a serialization convention rather than an explicit
attribute, top-level classifications are marked ``evidence_level="inferred"``.
"""
from __future__ import annotations

import math
from collections import Counter
from itertools import combinations
from typing import Iterable, Optional

from .layout_schema import (
    LAYOUT_SCHEMA_VERSION, Border, BoxModel, Canvas, Component, ContainerInfo, Content,
    CoordinateSystem, Dependencies, Geometry, LayoutDashboard, LayoutDiagnostic, LayoutDiagnostics,
    LayoutDocument, LayoutTree, LayoutTreeDashboard, LayoutTreeNode, Positioning, Sides,
    SizeConstraints, Sizing, TextContent,
)
from .parse_workbook import TwbDocument, attrs, to_bool
from .schema import Dashboard, Rect, Workbook, Zone

GENERATOR = "twb-migrator/layout 0.2.0"
NORMALIZED_SCALE = 100000
CONTAINMENT_TOLERANCE_UNITS = 5  # Tableau rounds nested extents by a few units of 100000
NEAR_GAP_MAX_PX = 4.0  # report gaps of (0, 4] px between adjacent edges

KIND_TO_TYPE = {
    "worksheet": "visualization", "text": "text", "title": "title",
    "layout-flow": "container", "layout-basic": "container",
    "filter": "filter_control", "highlighter": "highlight_control", "paramctrl": "parameter_control",
    "color": "legend", "size": "legend", "shape": "legend", "map": "legend",
    "bitmap": "image", "web": "web", "empty": "spacer", "add-in": "extension",
    "dashboard-object": "button", "flipboard": "navigation", "flipboard-nav": "navigation",
    "currpage": "navigation",
}

SIDE_NAMES = ("top", "right", "bottom", "left")


# --------------------------------------------------------------------------
# Small geometry helpers
# --------------------------------------------------------------------------
def _r(v: float, nd: int) -> float:
    v = round(v, nd)
    return 0.0 if v == 0 else v  # avoid -0.0 in JSON


def _snap(v: float) -> int:
    return int(math.floor(v + 0.5))  # round half up, deterministic across platforms


def _scaled(raw: Rect, sx: float, sy: float, nd: int) -> Rect:
    return Rect(x=_r(raw.x * sx, nd), y=_r(raw.y * sy, nd), w=_r(raw.w * sx, nd), h=_r(raw.h * sy, nd))


def _snapped(px: Rect) -> Rect:
    left, top = _snap(px.x), _snap(px.y)
    right, bottom = _snap(px.x + px.w), _snap(px.y + px.h)
    return Rect(x=left, y=top, w=right - left, h=bottom - top)


def _intersection_area(a: Rect, b: Rect) -> float:
    w = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    h = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    return w * h if w > 0 and h > 0 else 0.0


def _contains(outer: Rect, inner: Rect, tol: float) -> bool:
    return (inner.x >= outer.x - tol and inner.y >= outer.y - tol
            and inner.x + inner.w <= outer.x + outer.w + tol
            and inner.y + inner.h <= outer.y + outer.h + tol)


# --------------------------------------------------------------------------
class _Ctx:
    def __init__(self, doc: TwbDocument, wb: Workbook, dash: Dashboard):
        self.doc, self.wb, self.dash = doc, wb, dash
        self.diags: list[LayoutDiagnostic] = []

    def diag(self, code, severity, subject, message, source=None, **details):
        self.diags.append(LayoutDiagnostic(code=code, severity=severity, dashboard=self.dash.name,
                                           subject=subject, message=message, details=details, source=source))


def _parse_canvas(text: str) -> Canvas:
    try:
        w, h = text.lower().split("x")
        c = Canvas(width=int(w), height=int(h))
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"canvas must look like 1200x700, got {text!r}") from e
    if c.width <= 0 or c.height <= 0:
        raise ValueError(f"canvas dimensions must be positive, got {text!r}")
    return c


# --------------------------------------------------------------------------
# Sizing and coordinate system
# --------------------------------------------------------------------------
def _sizing(ctx: _Ctx, override: Optional[Canvas]) -> Sizing:
    d = ctx.dash
    a = d.size.attributes
    ints = {k: int(a[k]) if a.get(k, "").lstrip("-").isdigit() else None
            for k in ("minwidth", "minheight", "maxwidth", "maxheight")}
    mode = a.get("sizing-mode")
    el = ctx.doc.resolve(d.source.xpath + "/size")
    s = Sizing(mode=mode, min_width=ints["minwidth"], min_height=ints["minheight"],
               max_width=ints["maxwidth"], max_height=ints["maxheight"], raw_attributes=dict(a),
               source=ctx.doc.ref(el[0]) if el else None)

    fixed = None
    if mode == "fixed":
        w = ints["maxwidth"] or ints["minwidth"]
        h = ints["maxheight"] or ints["minheight"]
        if (ints["minwidth"], ints["minheight"]) not in ((None, None), (ints["maxwidth"], ints["maxheight"])):
            ctx.diag("FIXED_SIZE_MIN_MAX_DIFFER", "warning", "dashboard.size",
                     "sizing-mode is fixed but min and max sizes differ; using max as the fixed size.",
                     s.source, min=[ints["minwidth"], ints["minheight"]], max=[ints["maxwidth"], ints["maxheight"]])
        if w and h:
            fixed = Canvas(width=w, height=h)
        else:
            ctx.diag("FIXED_SIZE_MISSING", "error", "dashboard.size",
                     "sizing-mode is fixed but width/height are missing; no pixel geometry.", s.source)

    if override is not None:
        s.reference_canvas, s.reference_source = override, "user-supplied"
        if fixed and (fixed.width, fixed.height) != (override.width, override.height):
            ctx.diag("CANVAS_OVERRIDE_DIFFERS", "warning", "dashboard.size",
                     f"User canvas {override.width}x{override.height} differs from the workbook's fixed size "
                     f"{fixed.width}x{fixed.height}.", s.source)
        else:
            ctx.diag("CANVAS_USER_SUPPLIED", "info", "dashboard.size",
                     f"Pixel geometry uses the user-supplied canvas {override.width}x{override.height}.", s.source)
    elif fixed:
        s.reference_canvas, s.reference_source = fixed, "fixed-size"
    else:
        why = {"range": "range sizing has no single canvas (min/max only)",
               "automatic": "automatic sizing follows the viewer's window",
               "vscroll": "vscroll sizing fixes only the width"}.get(mode or "", f"sizing-mode={mode!r}")
        ctx.diag("NO_REFERENCE_CANVAS", "warning", "dashboard.size",
                 f"No reference canvas: {why}. Geometry that needs the canvas is left empty "
                 "(pixels for normalized coordinates, fractions for pixel coordinates); "
                 "pass --canvas WxH to compute it.", s.source)
    return s


def _coordinate_system(ctx: _Ctx, canvas: Optional[Canvas]) -> CoordinateSystem:
    zones_el = ctx.doc.resolve(ctx.dash.source.xpath + "/zones")[0]
    za = attrs(zones_el)
    is_pixels = to_bool(za.get("is-pixels")) is True
    rects = [z.layout.raw for z in ctx.dash.zones.values() if z.layout.raw]
    max_r = max((r.x + r.w for r in rects), default=None)
    max_b = max((r.y + r.h for r in rects), default=None)
    cs = CoordinateSystem(units="pixels" if is_pixels else "normalized",
                          scale=None if is_pixels else NORMALIZED_SCALE,
                          zones_attributes=za, max_right=max_r, max_bottom=max_b)
    if is_pixels:
        cs.evidence.append("<zones is-pixels='true'>: zone x/y/w/h are pixels.")
    else:
        cs.evidence.append("<zones> has no is-pixels='true': zone x/y/w/h are normalized units "
                           f"(0..{NORMALIZED_SCALE} of the canvas).")
        if max_r is not None:
            cs.evidence.append(f"Observed extents: max right={max_r:g}, max bottom={max_b:g} "
                               f"(<= {NORMALIZED_SCALE}).")
        bad = [z for z in ctx.dash.zones.values() if z.layout.raw and (
            min(z.layout.raw.x, z.layout.raw.y, z.layout.raw.w, z.layout.raw.h) < 0
            or z.layout.raw.x + z.layout.raw.w > NORMALIZED_SCALE + CONTAINMENT_TOLERANCE_UNITS
            or z.layout.raw.y + z.layout.raw.h > NORMALIZED_SCALE + CONTAINMENT_TOLERANCE_UNITS)]
        for z in bad:
            ctx.diag("COORDINATE_OUT_OF_RANGE", "error", f"zone:{z.zone_id}",
                     f"Raw geometry {z.layout.raw.model_dump()} leaves the 0..{NORMALIZED_SCALE} canvas.", z.source)
        if max_r is not None and max(max_r, max_b) < NORMALIZED_SCALE * 0.5:
            ctx.diag("COORDINATE_SCALE_SUSPECT", "warning", "dashboard.zones",
                     f"Zones use under half of the {NORMALIZED_SCALE} scale; the coordinate units may not be "
                     "normalized. Pixel geometry may be wrong.", ctx.doc.ref(zones_el))
        # Only top-level zones carry authored positions; tiled children get a proportional share of
        # their container (e.g. 595px / 4.4625 = 133.33px), so they are legitimately off-grid.
        top_rects = [ctx.dash.zones[r].layout.raw for r in ctx.dash.root_zone_ids if ctx.dash.zones[r].layout.raw]
        if canvas and top_rects:
            sx, sy = canvas.width / NORMALIZED_SCALE, canvas.height / NORMALIZED_SCALE
            edges = [v for r in top_rects for v in (r.x * sx, (r.x + r.w) * sx, r.y * sy, (r.y + r.h) * sy)]
            cs.pixel_grid_max_residual = _r(max(abs(v - _snap(v)) for v in edges), 4)
            cs.evidence.append(f"On the {canvas.width}x{canvas.height} canvas every top-level zone edge is within "
                               f"{cs.pixel_grid_max_residual}px of an integer pixel (tiled children excluded: "
                               "containers divide their space proportionally).")
            if cs.pixel_grid_max_residual > 0.05:
                ctx.diag("PIXEL_GRID_MISFIT", "warning", "dashboard.zones",
                         f"Zone edges land up to {cs.pixel_grid_max_residual}px off the integer pixel grid; the "
                         "reference canvas may differ from the size the dashboard was authored at.",
                         ctx.doc.ref(zones_el))
    if za.get("use-insets"):
        cs.evidence.append(f"<zones use-insets='{za['use-insets']}'> present (not interpreted).")
    return cs


# --------------------------------------------------------------------------
# Per-component pieces
# --------------------------------------------------------------------------
def _geometry(z: Zone, parent: Optional[Zone], cs: CoordinateSystem, canvas: Optional[Canvas]) -> Geometry:
    raw = z.layout.raw
    g = Geometry(raw=raw)
    if raw is None:
        return g
    if cs.units == "normalized":
        g.fraction = _scaled(raw, 1 / NORMALIZED_SCALE, 1 / NORMALIZED_SCALE, 6)
        if canvas:
            g.pixels = _scaled(raw, canvas.width / NORMALIZED_SCALE, canvas.height / NORMALIZED_SCALE, 4)
    else:
        g.pixels = raw
        if canvas:
            g.fraction = _scaled(raw, 1 / canvas.width, 1 / canvas.height, 6)
    if g.pixels:
        g.pixels_snapped = _snapped(g.pixels)
    praw = parent.layout.raw if parent else None
    if praw is not None and praw.w > 0 and praw.h > 0:
        g.parent_relative_fraction = Rect(x=_r((raw.x - praw.x) / praw.w, 6), y=_r((raw.y - praw.y) / praw.h, 6),
                                          w=_r(raw.w / praw.w, 6), h=_r(raw.h / praw.h, 6))
    return g


def _box(ctx: _Ctx, z: Zone) -> BoxModel:
    b = BoxModel(raw_formats=dict(z.style), sources=list(z.style_sources))
    border = Border()

    def num(key, val):
        try:
            return float(val)
        except (TypeError, ValueError):
            b.unmapped_formats[key] = val
            ctx.diag("STYLE_VALUE_NOT_NUMERIC", "warning", f"zone:{z.zone_id}",
                     f"zone-style {key}={val!r} is not numeric; kept raw.", z.source)
            return None

    def split(key):
        head, _, tail = key.rpartition("-")
        return (head, tail) if tail in SIDE_NAMES else (key, "")

    # shorthand keys first so a per-side value (margin-top) wins over its shorthand (margin)
    for key in sorted(z.style, key=lambda k: bool(split(k)[1])):
        val = z.style[key]
        base, side = split(key)
        sides = [side] if side else list(SIDE_NAMES)
        if base in ("margin", "padding", "border-width"):
            v = num(key, val)
            target = {"margin": b.margin, "padding": b.padding, "border-width": border.width}[base]
            for s in sides:
                setattr(target, s, v)
        elif base in ("border-style", "border-color"):
            target = border.style if base == "border-style" else border.color
            for s in sides:
                target[s] = val
        elif key == "background-color":
            b.background_color = val
        elif key == "background-transparency":
            b.background_transparency = val
        elif key in ("halign", "valign"):
            setattr(b, key, val)
        else:
            b.unmapped_formats[key] = val
    b.border = border
    return b


def _constraints(z: Zone, el) -> SizeConstraints:
    a = z.attributes
    lc = el.find("layout-cache")
    return SizeConstraints(
        is_fixed=to_bool(a.get("is-fixed")),
        fixed_size=int(a["fixed-size"]) if a.get("fixed-size", "").lstrip("-").isdigit() else None,
        hidden=to_bool(a.get("hidden")), hidden_by_user=to_bool(a.get("hidden-by-user")),
        layout_cache=attrs(lc) if lc is not None else {})


def _control_caption(wb: Workbook, z: Zone) -> Optional[str]:
    """Human caption for a control's field (parameter caption or datasource field caption)."""
    f = z.control_field
    if f is None:
        return None
    if f.datasource == "Parameters":
        p = next((p for p in wb.parameters if p.parameter_id == f.raw), None)
        return (p.caption or p.name) if p else f.instance
    ds = next((d for d in wb.datasources if d.datasource_id == f.datasource), None)
    fld = next((x for x in ds.fields if x.name == f"[{f.field}]"), None) if ds else None
    base = (fld.caption if fld and fld.caption else f.field)
    return f"{f.derivation}({base})" if f.derivation and f.derivation != "None" else base


def _content(z: Zone, ctype: str, wb: Workbook) -> Content:
    c = Content()
    a = z.attributes
    if ctype == "visualization":
        c.worksheet, c.show_title = z.worksheet, z.show_title
    if z.text is not None:
        c.text = TextContent(text=z.text.text, runs=z.text.runs, field_refs=z.text.field_refs, source=z.text.source)
    if ctype in ("filter_control", "highlight_control", "parameter_control", "legend"):
        c.control_field, c.control_mode = z.control_field, z.control_mode
        c.control_options = {k: v for k, v in a.items()
                             if k not in ("x", "y", "w", "h", "id", "name", "param", "mode", "type-v2")}
    if ctype in ("filter_control", "highlight_control"):
        c.filter_id, c.filter_scope, c.card_origin_sheet = z.linked_filter_id, z.linked_filter_scope, z.control_sheet
    if ctype == "parameter_control":
        c.parameter_id = z.linked_parameter_id
    if ctype == "legend":
        c.legend_kind, c.card_origin_sheet = z.kind, a.get("name")
    if ctype == "web":
        c.url = a.get("url")
    if ctype == "image":
        c.image = {k: a[k] for k in ("image-file-url", "is-centered", "is-scaled", "alt-text") if k in a}
    return c


# --------------------------------------------------------------------------
# Dependencies (references only; resolution happens in Phase 3)
# --------------------------------------------------------------------------
def _sheet_dependencies(wb: Workbook, sheet_name: str, dash_name: str) -> Dependencies:
    ws = next((w for w in wb.worksheets if w.name == sheet_name), None)
    if ws is None:
        return Dependencies()
    calc_params = {f"[{ds.datasource_id}].{c.field}": c.references_parameters
                   for ds in wb.datasources for c in ds.calculations}
    params: list[str] = []

    def add_param(p):
        if p not in params:
            params.append(p)

    for f in ws.field_dependencies:
        for p in calc_params.get(f, []):
            add_param(p)
    texts = [ws.title] + [p.tooltip for p in ws.panes] + [p.label for p in ws.panes]
    for t in texts:
        for r in (t.field_refs if t else []):
            if r.datasource == "Parameters":
                add_param(r.raw)
    for b in wb.dynamic_bindings:
        if b.worksheet == sheet_name and b.bound_to and b.bound_to.datasource == "Parameters":
            add_param(b.bound_to.raw)
    filters = [f.filter_id for f in wb.shared_filters if f.scope == "datasource" and f.owner in ws.datasources]
    filters += [f.filter_id for f in ws.filters]
    return Dependencies(
        datasources=[d for d in ws.datasources if d != "Parameters"],
        fields=list(ws.field_dependencies), parameters=params, filters=filters,
        action_sources=[a.name for a in wb.actions
                        if a.source_worksheet == sheet_name and a.source_dashboard in (None, dash_name)],
        action_targets=[a.name for a in wb.actions if any(t.worksheet == sheet_name for t in a.effective_targets)])


def _link_dependencies(comps: dict[str, Component], wb: Workbook, dash_name: str) -> None:
    for c in comps.values():
        if c.component_type == "visualization" and c.content.worksheet:
            c.dependencies = _sheet_dependencies(wb, c.content.worksheet, dash_name)
    vis = [c for c in comps.values() if c.component_type == "visualization"]
    for c in comps.values():
        d = c.dependencies
        if c.component_type in ("filter_control", "highlight_control"):
            if c.content.control_field:
                d.fields = [c.content.control_field.raw]
                if c.content.control_field.datasource:
                    d.datasources = [c.content.control_field.datasource]
            if c.content.filter_id:
                d.filters = [c.content.filter_id]
                d.affects_components = [v.component_id for v in vis if c.content.filter_id in v.dependencies.filters]
        elif c.component_type == "parameter_control" and c.content.parameter_id:
            d.parameters = [c.content.parameter_id]
            d.affects_components = [v.component_id for v in vis if c.content.parameter_id in v.dependencies.parameters]
        elif c.component_type == "legend":
            if c.content.control_field:
                d.fields = [c.content.control_field.raw]
            d.affects_components = [v.component_id for v in vis if v.content.worksheet == c.content.card_origin_sheet]
        elif c.content.text is not None:
            d.parameters = [r.raw for r in c.content.text.field_refs if r.datasource == "Parameters"]
            d.fields = [r.raw for r in c.content.text.field_refs if r.datasource != "Parameters"]


# --------------------------------------------------------------------------
# Structural checks
# --------------------------------------------------------------------------
def _tiling(ctx: _Ctx, comp: Component, comps: dict[str, Component]) -> Optional[dict]:
    """For a flow container: do the children tile it exactly along the flow axis?"""
    info = comp.container
    if info is None or info.tableau_type != "layout-flow" or not info.orientation:
        return None
    box = comp.geometry.raw
    kids = [comps[k] for k in info.child_ids if comps[k].geometry.raw is not None]
    if box is None or not kids:
        return None
    vertical = info.orientation == "vertical"
    pos, size = ("y", "h") if vertical else ("x", "w")
    cpos, csize = ("x", "w") if vertical else ("y", "h")

    def g(c, k):
        return getattr(c.geometry.raw, k)

    in_pos_order = sorted(kids, key=lambda c: g(c, pos))
    result = {
        "axis": "vertical" if vertical else "horizontal",
        "order_matches_document": [c.component_id for c in in_pos_order] == [c.component_id for c in kids],
        "start_gap_units": _r(g(in_pos_order[0], pos) - getattr(box, pos), 4),
        "end_gap_units": _r(getattr(box, pos) + getattr(box, size)
                            - (g(in_pos_order[-1], pos) + g(in_pos_order[-1], size)), 4),
        "gaps": [], "overlaps": [], "cross_axis_mismatches": [],
    }
    for a, b in zip(in_pos_order, in_pos_order[1:]):
        delta = g(b, pos) - (g(a, pos) + g(a, size))
        if delta > 0:
            result["gaps"].append({"after": a.component_id, "before": b.component_id, "units": _r(delta, 4)})
        elif delta < 0:
            result["overlaps"].append({"a": a.component_id, "b": b.component_id, "units": _r(-delta, 4)})
    for c in kids:
        if (g(c, cpos), g(c, csize)) != (getattr(box, cpos), getattr(box, csize)):
            result["cross_axis_mismatches"].append(
                {"child": c.component_id, cpos: g(c, cpos), csize: g(c, csize),
                 f"container_{cpos}": getattr(box, cpos), f"container_{csize}": getattr(box, csize)})
    result["exact"] = (not result["gaps"] and not result["overlaps"] and not result["cross_axis_mismatches"]
                       and result["start_gap_units"] == 0 and result["end_gap_units"] == 0)
    subj = f"zone:{comp.component_id}"
    if result["overlaps"]:
        ctx.diag("CONTAINER_TILING_OVERLAP", "error", subj, "Children of a flow container overlap.", comp.source,
                 overlaps=result["overlaps"])
    if result["gaps"] or result["start_gap_units"] or result["end_gap_units"]:
        ctx.diag("CONTAINER_TILING_GAP", "warning", subj, "Children do not fill the flow container end to end.",
                 comp.source, gaps=result["gaps"], start_gap_units=result["start_gap_units"],
                 end_gap_units=result["end_gap_units"])
    if result["cross_axis_mismatches"]:
        ctx.diag("CONTAINER_CROSS_AXIS_MISMATCH", "warning", subj,
                 "Children do not span the full cross-axis of the flow container.", comp.source,
                 mismatches=result["cross_axis_mismatches"])
    if not result["order_matches_document"]:
        ctx.diag("CONTAINER_ORDER_MISMATCH", "warning", subj,
                 "Document order of children differs from their position order.", comp.source)
    return result


def _px(_c: Component, cs: CoordinateSystem, canvas: Optional[Canvas], v_units: float, axis: str) -> Optional[float]:
    if cs.units == "pixels":
        return v_units
    if canvas is None:
        return None
    return v_units * (canvas.width if axis == "x" else canvas.height) / NORMALIZED_SCALE


def _structure_checks(ctx: _Ctx, comps: dict[str, Component], roots: list[str],
                      cs: CoordinateSystem, canvas: Optional[Canvas]) -> dict:
    stats = Counter()
    tol = CONTAINMENT_TOLERANCE_UNITS if cs.units == "normalized" else 0

    for c in comps.values():
        if c.geometry.raw is None:
            ctx.diag("MISSING_GEOMETRY", "error", f"zone:{c.component_id}",
                     "Zone lacks one of x/y/w/h; no geometry derived (nothing is guessed).", c.source,
                     attributes={k: c.raw_attributes.get(k) for k in "xywh"})
            continue
        if c.geometry.raw.w <= 0 or c.geometry.raw.h <= 0:
            ctx.diag("ZERO_AREA_ZONE", "warning", f"zone:{c.component_id}", "Zone has zero or negative area.",
                     c.source, raw=c.geometry.raw.model_dump())
        if c.parent_id:
            p = comps[c.parent_id]
            if p.geometry.raw is not None and not _contains(p.geometry.raw, c.geometry.raw, tol):
                ctx.diag("CHILD_OUTSIDE_PARENT", "error", f"zone:{c.component_id}",
                         f"Zone extends outside its parent container #{p.component_id}.", c.source,
                         child=c.geometry.raw.model_dump(), parent=p.geometry.raw.model_dump())
                stats["child_outside_parent"] += 1
        if c.children and c.component_type != "container":
            ctx.diag("NON_CONTAINER_HAS_CHILDREN", "warning", f"zone:{c.component_id}",
                     f"A {c.tableau_kind!r} zone has child zones.", c.source, children=c.children)
        if c.constraints.hidden:
            ctx.diag("HIDDEN_ZONE", "info", f"zone:{c.component_id}", "Zone is hidden in Tableau.", c.source)

    # overlaps among siblings (same parent), and among top-level zones
    groups = [roots] + [c.children for c in comps.values() if c.children]
    for group in groups:
        for a_id, b_id in combinations(group, 2):
            a, b = comps[a_id], comps[b_id]
            if a.geometry.raw is None or b.geometry.raw is None:
                continue
            area = _intersection_area(a.geometry.raw, b.geometry.raw)
            if not area:
                continue
            pair = f"zone:{a_id}+zone:{b_id}"
            floating = {a.positioning.mode, b.positioning.mode}
            tiled_root_involved = any(x.parent_id is None and x.positioning.mode == "tiled" for x in (a, b))
            if "floating" in floating and tiled_root_involved:
                stats["expected_overlaps"] += 1  # floating object drawn over the tiled layout
            elif floating == {"floating"}:
                stats["floating_overlaps"] += 1
                ctx.diag("FLOATING_OVERLAP", "warning", pair,
                         "Floating zones overlap; render_order decides which is on top.", a.source,
                         area_units=_r(area, 2), top=max((a, b), key=lambda x: x.render_order).component_id)
            else:
                stats["unexpected_overlaps"] += 1
                ctx.diag("UNEXPECTED_OVERLAP", "error", pair, "Tiled sibling zones overlap.", a.source,
                         area_units=_r(area, 2))

    # near-adjacent gaps: edges that almost touch (e.g. 2px), between siblings and against the canvas
    if cs.units == "pixels" or canvas is not None:
        for group in groups:
            for a_id, b_id in combinations(group, 2):
                a, b = comps[a_id].geometry.raw, comps[b_id].geometry.raw
                if a is None or b is None:
                    continue
                for axis, (lo, hi) in (("y", ("x", "w")), ("x", ("y", "h"))):
                    span = min(getattr(a, lo) + getattr(a, hi), getattr(b, lo) + getattr(b, hi)) - max(
                        getattr(a, lo), getattr(b, lo))
                    if span <= 0:
                        continue
                    size = "h" if axis == "y" else "w"
                    first, second = (a, b) if getattr(a, axis) <= getattr(b, axis) else (b, a)
                    gap_units = getattr(second, axis) - (getattr(first, axis) + getattr(first, size))
                    gap_px = _px(comps[a_id], cs, canvas, gap_units, axis)
                    if gap_px is not None and 0 < gap_px <= NEAR_GAP_MAX_PX:
                        f_id = a_id if first is a else b_id
                        s_id = b_id if first is a else a_id
                        stats["near_gaps"] += 1
                        ctx.diag("NEAR_ADJACENT_GAP", "info", f"zone:{f_id}->zone:{s_id}",
                                 f"{gap_px:.3g}px gap between #{f_id} and #{s_id} along {axis}.",
                                 comps[s_id].source, axis=axis, gap_units=_r(gap_units, 4), gap_px=_r(gap_px, 4),
                                 cause=_gap_cause(comps, f_id, s_id))
        extent = NORMALIZED_SCALE if cs.units == "normalized" else None
        for rid in roots:
            r = comps[rid].geometry.raw
            if r is None:
                continue
            ends = {"right": (r.x + r.w, "x"), "bottom": (r.y + r.h, "y")}
            for edge, (v, axis) in ends.items():
                full = extent if extent is not None else (canvas.width if axis == "x" else canvas.height) if canvas else None
                if full is None:
                    continue
                gap_px = _px(comps[rid], cs, canvas, full - v, axis)
                if gap_px is not None and 0 < gap_px <= NEAR_GAP_MAX_PX:
                    stats["canvas_edge_gaps"] += 1
                    ctx.diag("CANVAS_EDGE_GAP", "info", f"zone:{rid}",
                             f"{gap_px:.3g}px between #{rid}'s {edge} edge and the canvas {edge}.",
                             comps[rid].source, edge=edge, gap_units=_r(full - v, 4), gap_px=_r(gap_px, 4),
                             cause=_gap_cause(comps, rid, None))
    return dict(stats)


def _gap_cause(comps: dict[str, Component], a_id: str, b_id: Optional[str]) -> dict:
    """Evidence for where a gap comes from: a container's stored geometry, or its padding."""
    out = {}
    for cid in filter(None, (a_id, b_id)):
        c = comps[cid]
        if c.component_type != "container":
            continue
        has_pad = any(v is not None for v in c.box.padding.model_dump().values())
        has_margin = any(v is not None for v in c.box.margin.model_dump().values())
        tiling = c.container.tiling if c.container else None
        out[cid] = {
            "container_padding": c.box.padding.model_dump() if has_pad else None,
            "container_margin": c.box.margin.model_dump() if has_margin else None,
            "children_tile_exactly": tiling.get("exact") if tiling else None,
            "conclusion": ("container padding/margin" if (has_pad or has_margin)
                           else "container's own stored x/y/w/h (no padding or margin on the container)"),
        }
    return out


# --------------------------------------------------------------------------
# Main entry points
# --------------------------------------------------------------------------
def _positioning(z: Zone, tiled_root: Optional[str], parent: Optional[Zone]) -> Positioning:
    if parent is not None:
        return Positioning(mode="tiled", evidence_level="structural",
                           basis=f"nested in container #{parent.zone_id} ({parent.kind}"
                                 f"{', ' + parent.container_orientation if parent.container_orientation else ''})")
    if z.zone_id == tiled_root:
        return Positioning(mode="tiled", evidence_level="inferred",
                           basis="first top-level layout-basic container: Tableau's tiled root")
    if tiled_root is not None:
        return Positioning(mode="floating", evidence_level="inferred",
                           basis=f"top-level zone outside the tiled root #{tiled_root}: Tableau stores floating "
                                 "objects as siblings of the tiled root")
    return Positioning(mode="floating", evidence_level="inferred",
                       basis="dashboard has no tiled root (layout-basic) container; top-level zone is positioned "
                             "only by its own stored x/y/w/h")


def build_layout(doc: TwbDocument, wb: Workbook, canvas: Optional[str | Canvas] = None
                 ) -> tuple[LayoutDocument, LayoutTree, LayoutDiagnostics]:
    override = _parse_canvas(canvas) if isinstance(canvas, str) else canvas
    dashboards, trees, all_diags = [], [], []
    summary: dict = {"dashboards": {}}

    for d in wb.dashboards:
        ctx = _Ctx(doc, wb, d)
        sizing = _sizing(ctx, override)
        cv = sizing.reference_canvas
        cs = _coordinate_system(ctx, cv)

        tops = [d.zones[r] for r in d.root_zone_ids]
        tiled_root = next((z.zone_id for z in tops if z.kind == "layout-basic"), None)
        floating_tops = [z for z in tops if z.zone_id != tiled_root]
        if floating_tops:
            ctx.diag("POSITIONING_INFERRED", "info", "dashboard.zones",
                     f"{len(floating_tops)} top-level zone(s) classified floating by Tableau's serialization "
                     "convention (the TWB schema has no floating attribute). Confirm against a Tableau rendering "
                     "if layering matters.", ctx.doc.ref(ctx.doc.resolve(d.source.xpath + "/zones")[0]),
                     tiled_root=tiled_root, floating=[z.zone_id for z in floating_tops])

        order: list[str] = []

        def dfs(zid):
            order.append(zid)
            for k in d.zones[zid].children:
                dfs(k)

        for r in d.root_zone_ids:
            dfs(r)

        comps: dict[str, Component] = {}
        for i, zid in enumerate(order):
            z = d.zones[zid]
            parent = d.zones[z.parent_id] if z.parent_id else None
            el = doc.resolve(z.source.xpath)[0]
            ctype = KIND_TO_TYPE.get(z.kind, "unknown")
            if z.kind == "worksheet" and z.role != "visualization":
                ctype = "unknown"
            if ctype == "unknown":
                ctx.diag("UNSUPPORTED_COMPONENT", "warning", f"zone:{zid}",
                         f"Zone kind {z.kind!r} ({z.attributes.get('name', '')}) has no component mapping; "
                         "kept with geometry for layout only.", z.source)
            path, p = [], z.parent_id
            while p:
                path.insert(0, p)
                p = d.zones[p].parent_id
            label = z.worksheet or (z.text.text.strip() if z.text else None) or \
                _control_caption(wb, z) or z.attributes.get("name")
            comp = Component(
                component_id=zid, component_type=ctype, tableau_kind=z.kind, label=label,
                parent_id=z.parent_id, children=list(z.children), depth=z.depth, sibling_index=z.order,
                path=path, render_order=i, positioning=_positioning(z, tiled_root, parent),
                geometry=_geometry(z, parent, cs, cv), constraints=_constraints(z, el),
                box=_box(ctx, z), content=_content(z, ctype, wb),
                raw_attributes=dict(z.attributes), source=z.source)
            if ctype == "container":
                comp.container = ContainerInfo(tableau_type=z.kind, orientation=z.container_orientation,
                                               layout_strategy=z.attributes.get("layout-strategy-id"),
                                               child_ids=list(z.children))
            comps[zid] = comp

        # parent-relative pixels need both snapped boxes
        for c in comps.values():
            if c.parent_id and c.geometry.pixels_snapped and comps[c.parent_id].geometry.pixels_snapped:
                ps, cs_ = comps[c.parent_id].geometry.pixels_snapped, c.geometry.pixels_snapped
                c.geometry.parent_relative_pixels = Rect(x=cs_.x - ps.x, y=cs_.y - ps.y, w=cs_.w, h=cs_.h)
        for c in comps.values():
            if c.container:
                c.container.tiling = _tiling(ctx, c, comps)
        _link_dependencies(comps, wb, d.name)
        stats = _structure_checks(ctx, comps, list(d.root_zone_ids), cs, cv)

        devices = [x.get("name") for x in doc.resolve(d.source.xpath + "/devicelayouts/devicelayout")]
        if devices:
            ctx.diag("DEVICE_LAYOUTS_NOT_NORMALIZED", "warning", "dashboard.devicelayouts",
                     f"Device layouts {devices} exist; only the default layout is normalized.",
                     doc.ref(doc.resolve(d.source.xpath + "/devicelayouts")[0]))
        dashboards.append(LayoutDashboard(name=d.name, sizing=sizing, coordinate_system=cs,
                                          root_ids=list(d.root_zone_ids), component_order=order,
                                          components=comps, device_layouts=devices, source=d.source))
        trees.append(LayoutTreeDashboard(name=d.name, canvas=cv, roots=[_tree(comps, r) for r in d.root_zone_ids]))
        all_diags += ctx.diags
        sev = Counter(x.severity for x in ctx.diags)
        summary["dashboards"][d.name] = {
            "components": len(comps),
            "by_type": dict(sorted(Counter(c.component_type for c in comps.values()).items())),
            "by_positioning": dict(sorted(Counter(c.positioning.mode for c in comps.values()).items())),
            "containers": [c.component_id for c in comps.values() if c.component_type == "container"],
            "reference_canvas": cv.model_dump() if cv else None,
            "coordinate_units": cs.units,
            "with_pixel_geometry": sum(1 for c in comps.values() if c.geometry.pixels_snapped),
            "checks": {"unexpected_overlaps": stats.get("unexpected_overlaps", 0),
                       "floating_overlaps": stats.get("floating_overlaps", 0),
                       "expected_overlaps": stats.get("expected_overlaps", 0),
                       "child_outside_parent": stats.get("child_outside_parent", 0),
                       "near_gaps": stats.get("near_gaps", 0), "canvas_edge_gaps": stats.get("canvas_edge_gaps", 0)},
            "diagnostics_by_severity": dict(sorted(sev.items())),
        }

    src = wb.source
    return (LayoutDocument(generator=GENERATOR, phase1_schema_version=wb.schema_version, source=src,
                           dashboards=dashboards),
            LayoutTree(source=src, dashboards=trees),
            LayoutDiagnostics(source=src, summary=summary, diagnostics=all_diags))


def _tree(comps: dict[str, Component], cid: str) -> LayoutTreeNode:
    c = comps[cid]
    return LayoutTreeNode(id=cid, type=c.component_type, label=c.label, positioning=c.positioning.mode,
                          pixels_snapped=c.geometry.pixels_snapped, raw=c.geometry.raw,
                          source_xpath=c.source.xpath, children=[_tree(comps, k) for k in c.children])


def iter_components(layout: LayoutDocument) -> Iterable[Component]:
    for d in layout.dashboards:
        yield from d.components.values()


LAYOUT_FILES = ("dashboard_layout.json", "layout_tree.json", "layout_diagnostics.json")


def write_layout_outputs(layout: LayoutDocument, tree: LayoutTree, diags: LayoutDiagnostics,
                         out_dir) -> dict[str, str]:
    """Write the three Phase 2 files plus layout_manifest.json (LF line endings on every OS)."""
    import hashlib
    import json
    from pathlib import Path

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, model in zip(LAYOUT_FILES, (layout, tree, diags)):
        text = json.dumps(model.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        hashes[name] = hashlib.sha256(text.encode()).hexdigest()
    manifest = {"schema_version": LAYOUT_SCHEMA_VERSION, "generator": GENERATOR,
                "source": layout.source.model_dump(mode="json"), "files": hashes}
    (out / "layout_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8", newline="\n")
    return hashes


def layout_tree_text(tree: LayoutTree) -> str:
    lines = []
    for d in tree.dashboards:
        cv = f"{d.canvas.width}x{d.canvas.height}px" if d.canvas else "no reference canvas"
        lines.append(f"{d.name}  [{cv}]  snapped pixels")

        def show(n: LayoutTreeNode, prefix: str, last: bool):
            p = n.pixels_snapped
            geo = f"x={p.x:<5g} y={p.y:<5g} w={p.w:<5g} h={p.h:<5g}" if p else "no pixel geometry"
            lines.append(f"{prefix}{'└─ ' if last else '├─ '}#{n.id:<3} {n.type:<18} {n.positioning:<9} "
                         f"{(n.label or '')[:24]:<24} {geo}")
            for i, c in enumerate(n.children):
                show(c, prefix + ("   " if last else "│  "), i == len(n.children) - 1)

        for i, r in enumerate(d.roots):
            show(r, "", i == len(d.roots) - 1)
    return "\n".join(lines) + "\n"


__all__ = ["build_layout", "write_layout_outputs", "layout_tree_text", "LAYOUT_FILES",
           "LAYOUT_SCHEMA_VERSION", "iter_components"]
