"""ChartSpec: a charting-library-independent description of one worksheet's visualization.

Built from Phase 1 worksheet metadata (shelves, panes, encodings, styles, titles, datagraph)
and the Phase 3 Query Object (result column names). A renderer binds a ChartSpec to the
rows returned by POST /api/queries/{query_id}/execute and draws it with any library.

Honesty rules encoded in the schema
-----------------------------------
* ``inference.resolution`` says whether the chart type was stated by Tableau (``explicit``),
  deduced from evidence (``inferred``) or could not be determined (``unresolved``).
* every style either cites its TWB source (``source`` fields) or is listed in ``fallbacks``.
* columns are referenced by the query's output column names, never by position.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import Field

from extractor.schema import IRModel, SourceFile, SourceRef

CHARTSPEC_VERSION = "0.5.0"

ChartKind = Literal["kpi", "bar", "line", "table", "filled_map", "symbol_map", "scatter", "unresolved"]
Confidence = Literal["explicit", "high", "medium", "low", "none"]


class TextSegment(IRModel):
    """One piece of a title/tooltip: literal text, a result column, or a Tableau parameter."""

    text: Optional[str] = None
    column: Optional[str] = None  # query output column name
    field_instance: Optional[str] = None  # original Tableau reference of a placeholder
    parameter_id: Optional[str] = None  # e.g. [Parameters].[Parameter 1]
    runtime_parameter: Optional[str] = None  # API parameter name bound to it, if any
    default: Any = None  # the parameter's current/default value


class TextStyle(IRModel):
    bold: Optional[bool] = None
    italic: Optional[bool] = None
    align: Optional[Literal["left", "center", "right"]] = None
    font_size_pt: Optional[float] = None
    color: Optional[str] = None
    font_family: Optional[str] = None


class TitleSpec(IRModel):
    segments: list[TextSegment]
    style: TextStyle = Field(default_factory=TextStyle)
    dynamic: bool = False  # depends on a parameter or field value
    source: str


class AxisTitleSpec(IRModel):
    visible: bool
    segments: list[TextSegment] = Field(default_factory=list)
    source: str


class NumberFormat(IRModel):
    raw: Optional[str] = None
    decimals: Optional[int] = None
    thousands: bool = False
    percent: bool = False
    prefix: str = ""
    suffix: str = ""
    source: str


class ColorSpec(IRModel):
    mode: Literal["fixed", "sequential", "default"]
    colors: list[str] = Field(default_factory=list)
    column: Optional[str] = None  # column whose value drives a sequential palette
    source: str


class FieldBinding(IRModel):
    column: str
    caption: str
    field_instance: str
    temporal: bool = False
    continuous: bool = False
    semantic_role: Optional[str] = None
    axis_title: Optional[AxisTitleSpec] = None


class MeasureBinding(IRModel):
    column: str
    caption: str
    field_instance: str
    aggregation: str
    role: Literal["value", "color", "tooltip"] = "value"
    format: Optional[NumberFormat] = None
    color: ColorSpec
    labels: bool = False
    axis_title: Optional[AxisTitleSpec] = None


class MarkInfo(IRModel):
    pane_id: Optional[str] = None
    tableau_mark_class: Optional[str] = None
    axis_column: Optional[str] = None


class Inference(IRModel):
    resolution: Literal["explicit", "inferred", "unresolved"]
    confidence: Confidence
    rule: str
    evidence: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class GeoSpec(IRModel):
    column: str
    semantic_role: Optional[str] = None
    geometry: str  # where shapes come from; Tableau's generated geometry is not in the TWB
    matching: str


class Appearance(IRModel):
    background_color: Optional[str] = None
    text_color: Optional[str] = None
    mark_color: Optional[str] = None
    gridlines: Optional[bool] = None
    zero_line: Optional[bool] = None
    axis_line: Optional[bool] = None
    header_visible: Optional[bool] = None
    value_font_size_pt: Optional[float] = None
    value_bold: Optional[bool] = None


class SpecDiagnostic(IRModel):
    code: str
    severity: Literal["info", "warning", "error"]
    message: str


class ChartSpec(IRModel):
    spec_version: str = CHARTSPEC_VERSION
    worksheet_id: str
    worksheet_name: str
    query_id: Optional[str] = None
    kind: ChartKind
    layout: Literal["single", "facet_columns", "facet_rows", "kpi_row", "none"] = "single"
    orientation: Optional[Literal["horizontal", "vertical"]] = None
    inference: Inference
    marks: list[MarkInfo] = Field(default_factory=list)
    title: Optional[TitleSpec] = None
    category: Optional[FieldBinding] = None
    measures: list[MeasureBinding] = Field(default_factory=list)
    table_columns: list[str] = Field(default_factory=list)
    geo: Optional[GeoSpec] = None
    tooltip: Optional[list[TextSegment]] = None
    appearance: Appearance = Field(default_factory=Appearance)
    fallbacks: list[str] = Field(default_factory=list)
    diagnostics: list[SpecDiagnostic] = Field(default_factory=list)
    source_refs: dict[str, SourceRef] = Field(default_factory=dict)


class ChartSpecDocument(IRModel):
    schema_version: str = CHARTSPEC_VERSION
    generator: str
    source: SourceFile
    specs: list[ChartSpec]
