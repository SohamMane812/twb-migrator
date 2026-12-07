"""Normalized workbook intermediate representation (IR).

Every object extracted from a TWB carries a ``SourceRef`` so it can be traced
back to the exact Tableau XML element it came from. Nothing in this module is
specific to any one workbook.

Conventions
-----------
* ``raw`` / ``attributes`` fields keep Tableau's original strings untouched.
* Derived values (fractions, pixels, parsed field refs) sit next to the raw
  values, never in place of them.
* Anything the extractor cannot interpret is kept and listed in
  ``Workbook.unsupported`` with a reason - never silently dropped.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "0.1.0"


class IRModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------
# Traceability
# --------------------------------------------------------------------------
class SourceRef(IRModel):
    """Pointer to the originating XML element."""

    xpath: str
    line: Optional[int] = None


# --------------------------------------------------------------------------
# Field references  e.g. [federated.x].[avg:Calculation_1:qk]
# --------------------------------------------------------------------------
class FieldRef(IRModel):
    raw: str
    datasource: Optional[str] = None
    instance: str  # the inner bracket text, e.g. "avg:Calculation_1:qk"
    field: str  # base field name, e.g. "Calculation_1"
    derivation_code: Optional[str] = None  # e.g. "avg", "tmn", "none"
    derivation: Optional[str] = None  # human readable, e.g. "Avg", "Month-Trunc"
    type_code: Optional[str] = None  # nk / ok / qk
    role_type: Optional[str] = None  # nominal / ordinal / quantitative
    is_table_object: bool = False  # [__tableau_internal_object_id__] count-of-table
    special: Optional[str] = None  # measure_names | measure_values | generated_geo | action_group | None


class FormattedRun(IRModel):
    text: str
    attributes: dict[str, str] = Field(default_factory=dict)


class FormattedText(IRModel):
    """Tableau <formatted-text>. ``text`` is the raw concatenation of runs."""

    text: str
    runs: list[FormattedRun]
    field_refs: list[FieldRef] = Field(default_factory=list)  # <[..]> placeholders
    source: SourceRef


class StyleFormat(IRModel):
    element: Optional[str] = None  # style-rule element (axis, cell, mark...)
    attr: str
    value: Optional[str] = None
    qualifiers: dict[str, str] = Field(default_factory=dict)  # scope, field, class, data-class, id
    source: SourceRef


class StyleEncoding(IRModel):
    element: Optional[str] = None
    attributes: dict[str, str]
    palette: Optional[dict[str, Any]] = None
    source: SourceRef


class StyleBlock(IRModel):
    formats: list[StyleFormat] = Field(default_factory=list)
    encodings: list[StyleEncoding] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Dashboard / zones
# --------------------------------------------------------------------------
ZoneRole = Literal[
    "visualization",
    "filter_control",
    "parameter_control",
    "legend",
    "text",
    "image",
    "web",
    "container",
    "spacer",
    "title",
    "unknown",
]

ZoneCategory = Literal["card", "control", "layout", "decoration", "unknown"]


class Rect(IRModel):
    x: float
    y: float
    w: float
    h: float


class ZoneLayout(IRModel):
    """Phase 1 keeps only what Tableau stores. Derived geometry (fractions,
    reference pixels, parent-relative boxes) is added by Phase 2's layout
    normalizer so it can be debugged separately."""

    raw: Optional[Rect] = None  # Tableau 0..100000 units, exactly as stored
    coordinate_scale: int = 100000


class Zone(IRModel):
    zone_id: str
    kind: str  # Tableau's type-v2, or "worksheet" for sheet zones
    role: ZoneRole
    category: ZoneCategory
    parent_id: Optional[str] = None
    children: list[str] = Field(default_factory=list)
    depth: int
    order: int  # document order among siblings
    worksheet: Optional[str] = None  # for visualization zones
    show_title: Optional[bool] = None
    control_field: Optional[FieldRef] = None  # filter/param controls: the `param` attribute
    control_mode: Optional[str] = None  # list / radiolist / dropdown / slider ...
    # Zone `name` on a filter card: the sheet the card was created from. This is
    # NOT the filter's scope; see linked_filter_scope.
    control_sheet: Optional[str] = None
    linked_filter_id: Optional[str] = None
    linked_filter_scope: Optional[Literal["worksheet", "datasource"]] = None
    linked_parameter_id: Optional[str] = None
    container_orientation: Optional[Literal["vertical", "horizontal"]] = None
    layout: ZoneLayout
    style: dict[str, str] = Field(default_factory=dict)  # <zone-style><format>
    style_sources: list[SourceRef] = Field(default_factory=list)
    text: Optional[FormattedText] = None
    attributes: dict[str, str]
    source: SourceRef


class DashboardSize(IRModel):
    sizing_mode: Optional[str] = None
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    attributes: dict[str, str] = Field(default_factory=dict)


class Dashboard(IRModel):
    name: str
    size: DashboardSize
    root_zone_ids: list[str]
    zones: dict[str, Zone]  # flat index keyed by zone_id (tree via parent/children)
    datasources: list[str]
    viewpoints: dict[str, dict[str, str]] = Field(default_factory=dict)
    uuid: Optional[str] = None  # <simple-id uuid>: stable across renames
    source: SourceRef


# --------------------------------------------------------------------------
# Worksheets
# --------------------------------------------------------------------------
class ColumnInstance(IRModel):
    datasource: str
    name: str
    column: str
    derivation: Optional[str] = None
    type: Optional[str] = None
    pivot: Optional[str] = None
    source: SourceRef


class Shelf(IRModel):
    raw: str
    fields: list[FieldRef] = Field(default_factory=list)
    operators: list[str] = Field(default_factory=list)  # + (concat / multiple measures), / (nest), * (cross)


class Encoding(IRModel):
    channel: str  # color, size, text, tooltip, lod, geometry, ...
    field: Optional[FieldRef] = None
    attributes: dict[str, str] = Field(default_factory=dict)
    source: SourceRef


class Pane(IRModel):
    pane_id: Optional[str] = None
    mark_class: Optional[str] = None
    mark_resolved: bool  # False when Tableau stores "Automatic"
    x_axis_field: Optional[FieldRef] = None
    y_axis_field: Optional[FieldRef] = None
    encodings: list[Encoding] = Field(default_factory=list)
    tooltip: Optional[FormattedText] = None
    label: Optional[FormattedText] = None
    style: StyleBlock = Field(default_factory=StyleBlock)
    attributes: dict[str, str] = Field(default_factory=dict)
    source: SourceRef


class GroupFilter(IRModel):
    function: Optional[str] = None
    level: Optional[str] = None
    member: Optional[str] = None
    attributes: dict[str, str]
    children: list["GroupFilter"] = Field(default_factory=list)


FilterKind = Literal["action", "measure_names", "categorical", "quantitative", "other"]


class Filter(IRModel):
    filter_id: str
    scope: Literal["worksheet", "datasource"]
    owner: str  # worksheet name, or datasource id for shared filters
    field: FieldRef
    filter_class: Optional[str] = None
    kind: FilterKind
    action_name: Optional[str] = None
    enumeration: Optional[str] = None  # user:ui-enumeration (all / inclusive / exclusive)
    members: list[str] = Field(default_factory=list)
    range: Optional[dict[str, Optional[str]]] = None
    groupfilter: Optional[GroupFilter] = None
    attributes: dict[str, str] = Field(default_factory=dict)
    source: SourceRef


class Sort(IRModel):
    kind: str  # shelf-sort-v2, manual-sort, natural-sort, computed-sort
    field: Optional[FieldRef] = None
    direction: Optional[str] = None
    by_field: Optional[FieldRef] = None
    order: list[str] = Field(default_factory=list)
    attributes: dict[str, str] = Field(default_factory=dict)
    source: SourceRef


class Worksheet(IRModel):
    name: str
    title: Optional[FormattedText] = None
    datasources: list[str]
    column_instances: list[ColumnInstance]
    rows: Shelf
    cols: Shelf
    panes: list[Pane]
    filters: list[Filter]
    sorts: list[Sort]
    slices: list[FieldRef]
    aggregated: Optional[bool] = None
    mapsources: list[str] = Field(default_factory=list)
    style: StyleBlock = Field(default_factory=StyleBlock)
    field_dependencies: list[str] = Field(default_factory=list)  # distinct base fields used
    uuid: Optional[str] = None  # <simple-id uuid>: stable across renames
    source: SourceRef


# --------------------------------------------------------------------------
# Datasources
# --------------------------------------------------------------------------
class Connection(IRModel):
    name: Optional[str] = None
    caption: Optional[str] = None
    connection_class: Optional[str] = None
    directory: Optional[str] = None
    filename: Optional[str] = None
    attributes: dict[str, str]
    source: SourceRef


class PhysicalColumn(IRModel):
    name: str
    datatype: Optional[str] = None
    ordinal: Optional[int] = None


class PhysicalTable(IRModel):
    name: str
    table: Optional[str] = None
    connection: Optional[str] = None
    object_id: Optional[str] = None
    columns: list[PhysicalColumn]
    text_format: dict[str, str] = Field(default_factory=dict)  # header/separator/charset/locale
    declared_location: Optional[str] = None  # directory/name as recorded by Tableau
    data_availability: Literal["not_embedded", "embedded", "unknown"] = "unknown"
    relation_type: Literal["table", "text"] = "table"  # "text" = Tableau custom SQL
    custom_sql: Optional[str] = None  # verbatim custom SQL text when relation_type == "text"
    source: SourceRef


class Bin(IRModel):
    value: str  # group label (quotes stripped)
    value_raw: str
    default_name: Optional[str] = None
    members: list[str]  # exact strings, quotes stripped, whitespace preserved
    members_raw: list[str]


class Calculation(IRModel):
    field: str  # [Calculation_...]
    caption: Optional[str] = None
    datasource: str
    calc_class: Optional[str] = None  # tableau | categorical-bin | ...
    datatype: Optional[str] = None
    role: Optional[str] = None
    type: Optional[str] = None
    formula: Optional[str] = None
    base_column: Optional[str] = None  # for bins
    bins: list[Bin] = Field(default_factory=list)
    referenced_fields: list[str] = Field(default_factory=list)
    references_parameters: list[str] = Field(default_factory=list)
    parse_status: Literal["not_parsed", "parsed", "unsupported"] = "not_parsed"
    notes: list[str] = Field(default_factory=list)
    source: SourceRef


class DatasourceField(IRModel):
    name: str
    caption: Optional[str] = None
    datatype: Optional[str] = None
    role: Optional[str] = None
    type: Optional[str] = None
    semantic_role: Optional[str] = None
    hidden: Optional[bool] = None
    # physical: backed by a connection metadata-record; declared: a <column> with
    # no metadata or formula (Tableau-internal or generated)
    origin: Literal["physical", "calculated", "group", "table_object", "declared"]
    table: Optional[str] = None
    object_id: Optional[str] = None
    remote_name: Optional[str] = None
    default_aggregation: Optional[str] = None
    contains_null: Optional[bool] = None
    collation: dict[str, str] = Field(default_factory=dict)  # metadata-record <collation> attributes
    profiling_hints: dict[str, Any] = Field(default_factory=dict)
    sources: list[SourceRef] = Field(default_factory=list)


class Relationship(IRModel):
    kind: Literal["logical"] = "logical"
    operator: Optional[str] = None
    left_field: Optional[str] = None
    right_field: Optional[str] = None
    left_object_id: Optional[str] = None
    right_object_id: Optional[str] = None
    left_table: Optional[str] = None
    right_table: Optional[str] = None
    # <first-end-point>/<second-end-point> attributes: unique-key / guaranteed-value
    # encode Tableau's cardinality and referential-integrity options when set.
    left_endpoint: dict[str, str] = Field(default_factory=dict)
    right_endpoint: dict[str, str] = Field(default_factory=dict)
    validation_status: Literal["needs_data"] = "needs_data"
    notes: list[str] = Field(default_factory=list)
    source: SourceRef


class ActionGroup(IRModel):
    name: str
    caption: Optional[str] = None
    level: Optional[str] = None
    attributes: dict[str, str]
    source: SourceRef


class PhysicalJoin(IRModel):
    """Classic physical join (<relation type='join'>): fixes the row set for every query."""

    join_type: Optional[str] = None  # inner / left / right / full
    expression: Optional[dict[str, Any]] = None  # nested {op, args} tree of the ON clause
    left: Optional[str] = None  # relation name, or a nested join's id
    right: Optional[str] = None
    tables: list[str] = Field(default_factory=list)  # all table relations under this join
    source: SourceRef


class Union(IRModel):
    tables: list[str] = Field(default_factory=list)
    source: SourceRef


class Extract(IRModel):
    enabled: Optional[bool] = None
    connection_class: Optional[str] = None
    dbname: Optional[str] = None
    update_time: Optional[str] = None
    tables: list[str] = Field(default_factory=list)
    available: bool = False
    source: SourceRef


class Datasource(IRModel):
    datasource_id: str
    caption: Optional[str] = None
    is_parameters: bool
    connections: list[Connection]
    tables: list[PhysicalTable]
    fields: list[DatasourceField]
    calculations: list[Calculation]
    relationships: list[Relationship]
    action_groups: list[ActionGroup]
    extract: Optional[Extract] = None
    has_custom_sql: bool
    physical_joins: list[PhysicalJoin] = Field(default_factory=list)
    unions: list[Union] = Field(default_factory=list)
    start_of_week: Optional[str] = None  # <date-options start-of-week>
    attributes: dict[str, str]
    source: SourceRef


class ParameterMember(IRModel):
    value: str
    value_raw: str
    alias: Optional[str] = None


class Parameter(IRModel):
    parameter_id: str  # [Parameters].[Parameter 1]
    name: str  # internal [Parameter 1]
    caption: Optional[str] = None
    datatype: Optional[str] = None
    domain_type: Optional[str] = None  # list / range / any
    current_value: Optional[str] = None
    current_value_raw: Optional[str] = None
    members: list[ParameterMember] = Field(default_factory=list)
    range: Optional[dict[str, Optional[str]]] = None
    used_by_calculations: list[str] = Field(default_factory=list)
    source: SourceRef


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------
class ActionTarget(IRModel):
    worksheet: str
    filter_field: Optional[FieldRef] = None  # the [Action (...)] group field
    level: Optional[str] = None  # underlying field instance filtered
    evidence: SourceRef


class Action(IRModel):
    name: str
    caption: Optional[str] = None
    activation: Optional[str] = None
    auto_clear: Optional[bool] = None
    source_dashboard: Optional[str] = None
    source_worksheet: Optional[str] = None
    source_type: Optional[str] = None
    command: Optional[str] = None
    behavior: Literal["filter", "highlight", "url", "parameter", "set", "unknown"]
    params: dict[str, str] = Field(default_factory=dict)
    target_dashboard: Optional[str] = None
    excluded_sheets: list[str] = Field(default_factory=list)
    field_mapping: str  # "all" or "selected"
    effective_targets: list[ActionTarget] = Field(default_factory=list)
    source: SourceRef


# --------------------------------------------------------------------------
# Datagraph: Tableau 2024.x dynamic bindings (e.g. axis title <- parameter value)
# --------------------------------------------------------------------------
class DynamicBinding(IRModel):
    kind: str  # "axis_title" or the raw node kind when not interpreted
    worksheet: Optional[str] = None  # resolved from the sheet simple-id uuid
    target_field: Optional[FieldRef] = None  # e.g. the axis' field
    target_attributes: dict[str, str] = Field(default_factory=dict)
    bound_to: Optional[FieldRef] = None  # e.g. [Parameters].[Parameter 1]
    source_node: SourceRef
    target_node: SourceRef


# --------------------------------------------------------------------------
# Diagnostics / workbook root
# --------------------------------------------------------------------------
class Flag(IRModel):
    code: str
    severity: Literal["info", "warning", "blocker"]
    subject: str
    message: str
    source: Optional[SourceRef] = None


class Unsupported(IRModel):
    subject: str
    reason: str
    source: Optional[SourceRef] = None


class SourceFile(IRModel):
    file: str
    sha256: str
    bytes: int
    tableau_version: Optional[str] = None
    original_version: Optional[str] = None
    source_build: Optional[str] = None
    source_platform: Optional[str] = None


class Workbook(IRModel):
    schema_version: str = SCHEMA_VERSION
    generator: str
    source: SourceFile
    dashboards: list[Dashboard]
    worksheets: list[Worksheet]
    datasources: list[Datasource]
    parameters: list[Parameter]
    shared_filters: list[Filter]
    actions: list[Action]
    dynamic_bindings: list[DynamicBinding] = Field(default_factory=list)
    flags: list[Flag]
    unsupported: list[Unsupported]
    counts: dict[str, int]
