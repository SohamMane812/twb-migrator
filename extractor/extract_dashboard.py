"""Dashboard and zone extraction with layout normalization.

Zone classification is driven by Tableau's `type-v2` attribute (plus the
`name` attribute for sheet zones); it never depends on a specific workbook.
"""
from __future__ import annotations

from typing import Optional

from lxml import etree

from .extract_worksheets import _uuid
from .parse_workbook import TwbDocument, attrs, formatted_text, parse_field_ref, to_bool
from .schema import Dashboard, DashboardSize, Rect, Unsupported, Zone, ZoneLayout

SCALE = 100000

# type-v2 -> (role, category)
ZONE_TYPES: dict[str, tuple[str, str]] = {
    "filter": ("filter_control", "control"),
    "paramctrl": ("parameter_control", "control"),
    "color": ("legend", "control"),
    "size": ("legend", "control"),
    "shape": ("legend", "control"),
    "map": ("legend", "control"),
    "highlighter": ("filter_control", "control"),
    "text": ("text", "decoration"),
    "title": ("title", "decoration"),
    "bitmap": ("image", "decoration"),
    "web": ("web", "card"),
    "empty": ("spacer", "layout"),
    "layout-flow": ("container", "layout"),
    "layout-basic": ("container", "layout"),
}


def _rect(z: etree._Element) -> Optional[Rect]:
    vals = [z.get(k) for k in ("x", "y", "w", "h")]
    if any(v is None for v in vals):
        return None
    return Rect(**{k: float(v) for k, v in zip("xywh", vals)})


def _layout(raw: Optional[Rect]) -> ZoneLayout:
    # Phase 1: raw Tableau units only. Phase 2 derives fractions/pixels.
    return ZoneLayout(raw=raw, coordinate_scale=SCALE)


def extract_dashboards(doc: TwbDocument, worksheet_names: set[str]) -> tuple[list[Dashboard], list[Unsupported]]:
    dashboards, unsupported = [], []
    for d in doc.root.findall("./dashboards/dashboard"):
        size_el = d.find("size")
        sa = attrs(size_el) if size_el is not None else {}
        width = int(sa["maxwidth"]) if sa.get("maxwidth") else None
        height = int(sa["maxheight"]) if sa.get("maxheight") else None
        if sa.get("sizing-mode") == "fixed" and sa.get("minwidth"):
            width = width or int(sa["minwidth"])
            height = height or int(sa["minheight"])
        size = DashboardSize(sizing_mode=sa.get("sizing-mode"), width_px=width, height_px=height, attributes=sa)
        if not (width and height):
            unsupported.append(Unsupported(subject=f"dashboard:{d.get('name')}",
                                           reason="no fixed reference size; pixel geometry not computed",
                                           source=doc.ref(d)))

        zones: dict[str, Zone] = {}

        def walk(z: etree._Element, parent: Optional[Zone], depth: int, order: int) -> str:
            a = attrs(z)
            zid = a.get("id") or f"anon:{doc.tree.getpath(z)}"
            type_v2 = a.get("type-v2")
            if type_v2 is None and a.get("name"):
                kind = "worksheet"
                if a["name"] in worksheet_names:
                    role, cat = "visualization", "card"
                else:  # could be a nested dashboard/story reference
                    role, cat = "unknown", "unknown"
                    unsupported.append(Unsupported(subject=f"zone:{zid}",
                                                   reason=f"sheet zone '{a['name']}' is not a known worksheet",
                                                   source=doc.ref(z)))
            else:
                kind = type_v2 or "unknown"
                role, cat = ZONE_TYPES.get(kind, ("unknown", "unknown"))
                if role == "unknown":
                    unsupported.append(Unsupported(subject=f"zone:{zid}", reason=f"unrecognized zone type-v2={kind!r}",
                                                   source=doc.ref(z)))

            raw = _rect(z)
            zs = z.find("zone-style")
            style = {f.get("attr"): f.get("value") for f in zs.findall("format")} if zs is not None else {}
            orientation = None
            if role == "container":
                orientation = {"vert": "vertical", "horz": "horizontal"}.get(a.get("param", ""))
            control_field = None
            if role in ("filter_control", "parameter_control", "legend") and a.get("param"):
                control_field = parse_field_ref(a["param"])

            zone = Zone(
                zone_id=zid, kind=kind, role=role, category=cat,
                parent_id=parent.zone_id if parent else None, depth=depth, order=order,
                worksheet=a.get("name") if kind == "worksheet" else None,
                show_title=to_bool(a.get("show-title")) if kind == "worksheet" else None,
                control_field=control_field, control_mode=a.get("mode"),
                control_sheet=a.get("name") if role in ("filter_control", "legend") else None,
                container_orientation=orientation,
                layout=_layout(raw),
                style=style, style_sources=[doc.ref(f) for f in zs.findall("format")] if zs is not None else [],
                text=formatted_text(doc, z) if role in ("text", "title") else None,
                attributes=a, source=doc.ref(z))
            if zid in zones:
                unsupported.append(Unsupported(subject=f"zone:{zid}", reason="duplicate zone id", source=doc.ref(z)))
            zones[zid] = zone
            zone.children = [walk(c, zone, depth + 1, i) for i, c in enumerate(z.findall("zone"))]
            return zid

        roots = [walk(z, None, 0, i) for i, z in enumerate(d.findall("./zones/zone"))]

        viewpoints = {}
        win = next((w for w in doc.root.findall("./windows/window")
                    if w.get("class") == "dashboard" and w.get("name") == d.get("name")), None)
        if win is not None:
            for vp in win.findall("./viewpoints/viewpoint"):
                zoom = vp.find("zoom")
                viewpoints[vp.get("name")] = {"zoom": zoom.get("type")} if zoom is not None else {}

        dashboards.append(Dashboard(
            name=d.get("name"), size=size, root_zone_ids=roots, zones=zones,
            datasources=[x.get("name") for x in d.findall("./datasources/datasource")],
            viewpoints=viewpoints, uuid=_uuid(d), source=doc.ref(d)))
    return dashboards, unsupported
