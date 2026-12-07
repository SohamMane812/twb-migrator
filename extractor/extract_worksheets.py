"""Worksheet extraction: shelves, panes, marks, encodings, filters, sorts, styles."""
from __future__ import annotations

from lxml import etree

from .extract_datasources import build_filter
from .parse_workbook import (
    TwbDocument, attrs, formatted_text, parse_field_ref, parse_shelf_expression, style_block,
)
from .schema import ColumnInstance, Encoding, Pane, Shelf, Sort, Unsupported, Worksheet

# Elements under <worksheet>/<table>/<view> that we interpret. Anything else
# is reported as unsupported so it is never silently lost.
HANDLED_VIEW_TAGS = {"datasources", "datasource-dependencies", "filter", "shelf-sorts", "manual-sort",
                     "slices", "aggregation", "mapsources", "natural-sort", "computed-sort"}
HANDLED_TABLE_TAGS = {"view", "style", "panes", "rows", "cols"}
HANDLED_PANE_TAGS = {"view", "mark", "encodings", "style", "customized-tooltip", "customized-label"}


def _shelf(text: str | None) -> Shelf:
    fields, ops = parse_shelf_expression(text)
    return Shelf(raw=text or "", fields=fields, operators=ops)


def _pane(doc: TwbDocument, p: etree._Element, unsupported: list[Unsupported], sheet: str) -> Pane:
    mark = p.find("mark")
    mark_class = mark.get("class") if mark is not None else None
    encs = []
    enc_el = p.find("encodings")
    if enc_el is not None:
        for e in enc_el:
            a = attrs(e)
            col = a.pop("column", None)
            encs.append(Encoding(channel=e.tag, field=parse_field_ref(col) if col else None,
                                 attributes=a, source=doc.ref(e)))
    tt = p.find("customized-tooltip")
    lbl = p.find("customized-label")
    for child in p:
        if child.tag not in HANDLED_PANE_TAGS:
            unsupported.append(Unsupported(subject=f"worksheet:{sheet}:pane", reason=f"unhandled <{child.tag}>",
                                           source=doc.ref(child)))
    return Pane(
        pane_id=p.get("id"), mark_class=mark_class,
        mark_resolved=bool(mark_class) and mark_class != "Automatic",
        x_axis_field=parse_field_ref(p.get("x-axis-name")) if p.get("x-axis-name") else None,
        y_axis_field=parse_field_ref(p.get("y-axis-name")) if p.get("y-axis-name") else None,
        encodings=encs, tooltip=formatted_text(doc, tt), label=formatted_text(doc, lbl),
        style=style_block(doc, p.find("style")), attributes=attrs(p), source=doc.ref(p))


def _sorts(doc: TwbDocument, view: etree._Element) -> list[Sort]:
    out = []
    for s in view.findall("./shelf-sorts/shelf-sort-v2"):
        a = attrs(s)
        out.append(Sort(kind="shelf-sort-v2",
                        field=parse_field_ref(a["dimension-to-sort"]) if a.get("dimension-to-sort") else None,
                        direction=a.get("direction"),
                        by_field=parse_field_ref(a["measure-to-sort-by"]) if a.get("measure-to-sort-by") else None,
                        attributes=a, source=doc.ref(s)))
    for tag in ("manual-sort", "natural-sort", "computed-sort"):
        for s in view.findall(tag):
            a = attrs(s)
            out.append(Sort(kind=tag, field=parse_field_ref(a["column"]) if a.get("column") else None,
                            direction=a.get("direction"),
                            by_field=parse_field_ref(a["using"]) if a.get("using") else None,
                            order=[b.text or "" for b in s.findall("./dictionary/bucket")],
                            attributes=a, source=doc.ref(s)))
    return out


def _uuid(el) -> str | None:
    sid = el.find("simple-id")
    return sid.get("uuid").strip("{}").lower() if sid is not None and sid.get("uuid") else None


def extract_worksheets(doc: TwbDocument) -> tuple[list[Worksheet], list[Unsupported]]:
    sheets, unsupported = [], []
    for w in doc.root.findall("./worksheets/worksheet"):
        name = w.get("name")
        table = w.find("table")
        view = table.find("view") if table is not None else None
        if table is None or view is None:
            unsupported.append(Unsupported(subject=f"worksheet:{name}", reason="no <table>/<view>", source=doc.ref(w)))
            continue

        instances = []
        for dd in view.findall("datasource-dependencies"):
            for ci in dd.findall("column-instance"):
                a = attrs(ci)
                instances.append(ColumnInstance(datasource=dd.get("datasource"), name=a["name"], column=a["column"],
                                                derivation=a.get("derivation"), type=a.get("type"),
                                                pivot=a.get("pivot"), source=doc.ref(ci)))

        filters = [build_filter(doc, f, filter_id=f"{name}:{i}", scope="worksheet", owner=name)
                   for i, f in enumerate(view.findall("filter"), 1)]
        panes = [_pane(doc, p, unsupported, name) for p in table.findall("./panes/pane")]
        rows, cols = _shelf(table.findtext("rows")), _shelf(table.findtext("cols"))

        for parent, handled in ((view, HANDLED_VIEW_TAGS), (table, HANDLED_TABLE_TAGS)):
            for child in parent:
                if child.tag not in handled:
                    unsupported.append(Unsupported(subject=f"worksheet:{name}", reason=f"unhandled <{child.tag}>",
                                                   source=doc.ref(child)))

        deps: list[str] = []
        for ref in [*rows.fields, *cols.fields,
                    *[e.field for p in panes for e in p.encodings if e.field]]:
            key = f"[{ref.datasource}].[{ref.field}]"
            if key not in deps:
                deps.append(key)

        agg = view.find("aggregation")
        sheets.append(Worksheet(
            name=name, title=formatted_text(doc, w.find("./layout-options/title")),
            datasources=[d.get("name") for d in view.findall("./datasources/datasource")],
            column_instances=instances, rows=rows, cols=cols, panes=panes, filters=filters,
            sorts=_sorts(doc, view),
            slices=[parse_field_ref(c.text) for c in view.findall("./slices/column") if c.text],
            aggregated=(agg.get("value") == "true") if agg is not None else None,
            mapsources=[m.get("name") for m in view.findall("./mapsources/mapsource")],
            style=style_block(doc, table.find("style")), field_dependencies=deps,
            uuid=_uuid(w), source=doc.ref(w)))
    return sheets, unsupported
