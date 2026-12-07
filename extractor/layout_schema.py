"""Phase 2 IR: normalized dashboard layout and component (card) objects.

Design rules
------------
* Layout only. A component says *where* something sits and *what it refers
  to* (a worksheet name, a filter id, a parameter id). Chart configuration
  stays in the Phase 1 worksheet IR so one layout engine can host any chart.
* Every derived number sits next to the raw Tableau value it came from.
* Nothing is invented: when a value cannot be derived (no reference canvas,
  missing attribute) the field is ``None`` and a diagnostic explains why.
* Every component and diagnostic carries a SourceRef back to the TWB XML.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import Field

from .schema import FieldRef, FormattedRun, IRModel, Rect, SourceFile, SourceRef

LAYOUT_SCHEMA_VERSION = "0.2.0"

ComponentType = Literal[
    "visualization", "text", "title", "container", "filter_control", "highlight_control", "parameter_control",
    "legend", "image", "web", "spacer", "extension", "navigation", "button", "unknown",
]


# --------------------------------------------------------------------------
# Canvas, coordinate system
# --------------------------------------------------------------------------
class Canvas(IRModel):
    width: int
    height: int


class Sizing(IRModel):
    mode: Optional[str] = None  # Tableau sizing-mode: fixed / range / automatic / vscroll / unspecified
    min_width: Optional[int] = None
    min_height: Optional[int] = None
    max_width: Optional[int] = None
    max_height: Optional[int] = None
    reference_canvas: Optional[Canvas] = None  # canvas used for pixel geometry, if any
    reference_source: Optional[Literal["fixed-size", "user-supplied"]] = None
    raw_attributes: dict[str, str] = Field(default_factory=dict)
    source: Optional[SourceRef] = None


class CoordinateSystem(IRModel):
    units: Literal["normalized", "pixels"]
    scale: Optional[int] = None  # 100000 for normalized units
    origin: Literal["top-left"] = "top-left"
    y_axis: Literal["down"] = "down"
    zones_attributes: dict[str, str] = Field(default_factory=dict)  # raw <zones> attrs (is-pixels, use-insets)
    max_right: Optional[float] = None  # observed max x+w over all zones, raw units
    max_bottom: Optional[float] = None  # observed max y+h over all zones, raw units
    pixel_grid_max_residual: Optional[float] = None  # max |edge_px - round(edge_px)| over top-level zone edges
    evidence: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Component pieces
# --------------------------------------------------------------------------
class Geometry(IRModel):
    raw: Optional[Rect] = None  # exactly as stored in the TWB
    fraction: Optional[Rect] = None  # of the dashboard canvas, 0..1
    pixels: Optional[Rect] = None  # exact (unrounded) pixels on the reference canvas
    pixels_snapped: Optional[Rect] = None  # integer pixels; edges rounded so neighbours stay adjacent
    parent_relative_fraction: Optional[Rect] = None  # of the parent's box
    parent_relative_pixels: Optional[Rect] = None  # snapped, offset from parent's snapped origin


class Positioning(IRModel):
    mode: Literal["floating", "tiled", "unknown"]
    evidence_level: Literal["structural", "inferred"]
    basis: str


class ContainerInfo(IRModel):
    tableau_type: str  # layout-flow / layout-basic
    orientation: Optional[Literal["vertical", "horizontal"]] = None
    layout_strategy: Optional[str] = None  # raw layout-strategy-id, if present
    child_ids: list[str] = Field(default_factory=list)
    tiling: Optional[dict[str, Any]] = None  # result of the flow-tiling check


class SizeConstraints(IRModel):
    is_fixed: Optional[bool] = None
    fixed_size: Optional[int] = None
    hidden: Optional[bool] = None
    hidden_by_user: Optional[bool] = None
    layout_cache: dict[str, str] = Field(default_factory=dict)


class Sides(IRModel):
    top: Optional[float] = None
    right: Optional[float] = None
    bottom: Optional[float] = None
    left: Optional[float] = None


class Border(IRModel):
    width: Sides = Field(default_factory=Sides)
    style: dict[str, Optional[str]] = Field(default_factory=dict)  # top/right/bottom/left
    color: dict[str, Optional[str]] = Field(default_factory=dict)


class BoxModel(IRModel):
    """Only values present in <zone-style>; absent means 'Tableau default', not 0."""

    margin: Sides = Field(default_factory=Sides)
    padding: Sides = Field(default_factory=Sides)
    border: Border = Field(default_factory=Border)
    background_color: Optional[str] = None
    background_transparency: Optional[str] = None
    halign: Optional[str] = None
    valign: Optional[str] = None
    raw_formats: dict[str, str] = Field(default_factory=dict)
    unmapped_formats: dict[str, str] = Field(default_factory=dict)
    sources: list[SourceRef] = Field(default_factory=list)


class TextContent(IRModel):
    text: str
    runs: list[FormattedRun]
    field_refs: list[FieldRef] = Field(default_factory=list)
    source: SourceRef


class Content(IRModel):
    """References to what the component shows. Never chart configuration."""

    worksheet: Optional[str] = None  # -> worksheets.json  name
    show_title: Optional[bool] = None
    text: Optional[TextContent] = None
    control_field: Optional[FieldRef] = None
    control_mode: Optional[str] = None
    filter_id: Optional[str] = None  # -> filters.json  filter_id
    filter_scope: Optional[str] = None
    card_origin_sheet: Optional[str] = None  # sheet a filter/legend card was created from
    parameter_id: Optional[str] = None  # -> calculations.json  parameters[].parameter_id
    legend_kind: Optional[str] = None
    url: Optional[str] = None
    image: dict[str, str] = Field(default_factory=dict)
    control_options: dict[str, str] = Field(default_factory=dict)  # show-domain, values, ...


class Dependencies(IRModel):
    datasources: list[str] = Field(default_factory=list)
    fields: list[str] = Field(default_factory=list)
    parameters: list[str] = Field(default_factory=list)
    filters: list[str] = Field(default_factory=list)  # filter ids that constrain this component's data
    action_sources: list[str] = Field(default_factory=list)  # actions fired by selecting here
    action_targets: list[str] = Field(default_factory=list)  # actions that filter this component
    affects_components: list[str] = Field(default_factory=list)  # for controls: components they change


class Component(IRModel):
    component_id: str  # Tableau zone id
    component_type: ComponentType
    tableau_kind: str  # type-v2, or "worksheet" for sheet zones
    label: Optional[str] = None
    parent_id: Optional[str] = None
    children: list[str] = Field(default_factory=list)
    depth: int
    sibling_index: int
    path: list[str]  # ancestor ids from root, excluding self
    render_order: int  # document order (Tableau paints later zones over earlier ones)
    positioning: Positioning
    geometry: Geometry
    container: Optional[ContainerInfo] = None
    constraints: SizeConstraints = Field(default_factory=SizeConstraints)
    box: BoxModel = Field(default_factory=BoxModel)
    content: Content = Field(default_factory=Content)
    dependencies: Dependencies = Field(default_factory=Dependencies)
    raw_attributes: dict[str, str]
    source: SourceRef


# --------------------------------------------------------------------------
# Dashboard + document
# --------------------------------------------------------------------------
class LayoutDashboard(IRModel):
    name: str
    sizing: Sizing
    coordinate_system: CoordinateSystem
    root_ids: list[str]
    component_order: list[str]  # depth-first document order
    components: dict[str, Component]
    device_layouts: list[str] = Field(default_factory=list)  # names present but not normalized
    source: SourceRef


class LayoutDiagnostic(IRModel):
    code: str
    severity: Literal["info", "warning", "error"]
    dashboard: str
    subject: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    source: Optional[SourceRef] = None


class LayoutDocument(IRModel):
    schema_version: str = LAYOUT_SCHEMA_VERSION
    generator: str
    phase1_schema_version: str
    source: SourceFile
    dashboards: list[LayoutDashboard]


class LayoutTreeNode(IRModel):
    id: str
    type: ComponentType
    label: Optional[str] = None
    positioning: str
    pixels_snapped: Optional[Rect] = None
    raw: Optional[Rect] = None
    source_xpath: str
    children: list["LayoutTreeNode"] = Field(default_factory=list)


class LayoutTreeDashboard(IRModel):
    name: str
    canvas: Optional[Canvas] = None
    roots: list[LayoutTreeNode]


class LayoutTree(IRModel):
    schema_version: str = LAYOUT_SCHEMA_VERSION
    source: SourceFile
    dashboards: list[LayoutTreeDashboard]


class LayoutDiagnostics(IRModel):
    schema_version: str = LAYOUT_SCHEMA_VERSION
    source: SourceFile
    summary: dict[str, Any]
    diagnostics: list[LayoutDiagnostic]
