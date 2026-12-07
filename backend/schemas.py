"""API request / response contract (what the React frontend will consume).

Requests forbid unknown fields, so a client cannot smuggle SQL or file paths.
Responses are validated against these models before they are sent.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from compiler.query_schema import ActionMapping, ControlMapping, RuntimeParameter
from extractor.layout_schema import LayoutDashboard
from extractor.schema import DashboardSize, Rect
from vizspec.schema import ChartSpec


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- errors
class ErrorDetail(BaseModel):
    code: str = Field(description="machine-readable error code, e.g. missing_data_source")
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


# ---------------------------------------------------------------- health / discovery
class WorkbookHealth(BaseModel):
    workbook_id: str
    status: Literal["ok", "error"]
    error: Optional[str] = None
    problems: list[str] = Field(default_factory=list)
    dashboards: int = 0
    queries: int = 0
    data_label: Optional[str] = None
    data_dir_configured: Optional[bool] = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "error"]
    version: str
    configuration: dict[str, Any]
    workbooks: list[WorkbookHealth]


class DashboardSummary(BaseModel):
    dashboard_id: str
    name: str
    workbook_id: str
    workbook_file: str
    source_sha256: str
    data_label: str
    cards: int
    query_status: dict[str, int] = Field(description="count of the dashboard's queries by Phase 3 status")
    cards_execution_ready: int = Field(description="cards whose data is loaded and schema-valid right now")


class DashboardListResponse(BaseModel):
    dashboards: list[DashboardSummary]


class DashboardDetailResponse(BaseModel):
    dashboard_id: str
    name: str
    workbook_id: str
    data_label: str
    size: DashboardSize
    layout: LayoutDashboard = Field(description="Phase 2 normalized layout (dashboard_layout.json)")
    cards: list[dict[str, Any]] = Field(description="card_id -> worksheet -> query_id (query_mapping.json)")
    controls: list[ControlMapping]
    actions: list[ActionMapping]
    parameters: list[RuntimeParameter] = Field(description="runtime parameters accepted by this dashboard's queries")


# ---------------------------------------------------------------- cards
class CardEntry(BaseModel):
    card_id: str
    component_id: str
    component_type: str
    label: Optional[str] = None
    worksheet: Optional[str] = None
    worksheet_id: Optional[str] = None
    query_id: Optional[str] = None
    pixels_snapped: Optional[Rect] = None
    layout_ref: str
    metadata_status: Optional[str] = Field(None, description="Phase 3 status: executable / blocked_missing_data / unsupported")
    highest_level: Optional[str] = None
    execution_ready: bool = Field(description="true only if every source table is loaded and schema-valid now")
    blocked_by: list[str] = Field(default_factory=list)
    output_schema: list[dict[str, Any]] = Field(default_factory=list)


class ControlEntry(BaseModel):
    component_id: str
    component_type: str
    label: Optional[str] = None
    filter_id: Optional[str] = None
    parameter_id: Optional[str] = None
    runtime_parameters: list[RuntimeParameter]
    affects_card_ids: list[str]
    affects_query_ids: list[str]


class ActionEntry(BaseModel):
    action: str
    caption: Optional[str] = None
    source_card_ids: list[str]
    runtime_parameters: list[RuntimeParameter]
    target_card_ids: list[str]
    target_query_ids: list[str]
    auto_clear: Optional[bool] = None


class CardsResponse(BaseModel):
    dashboard_id: str
    workbook_id: str
    cards: list[CardEntry]
    controls: list[ControlEntry]
    actions: list[ActionEntry]


# ---------------------------------------------------------------- queries
class QueryMetadataResponse(BaseModel):
    query_id: str
    workbook_id: str
    worksheet: dict[str, str]
    datasource: dict[str, Any]
    dimensions: list[dict[str, Any]]
    measures: list[dict[str, Any]]
    calculated_expressions: list[dict[str, Any]]
    filters: list[dict[str, Any]]
    sort: list[dict[str, Any]]
    measure_names: list[dict[str, Any]]
    client_side: list[dict[str, Any]]
    output_schema: list[dict[str, Any]]
    parameters: list[dict[str, Any]]
    sql: Optional[str] = Field(None, description="parameterized SQL (read-only; clients cannot submit SQL)")
    sql_sha256: Optional[str] = None
    dialect: str
    validation: dict[str, Any]
    supported: bool
    unsupported: list[str]
    readiness: dict[str, Any]
    card_ids: list[str]
    diagnostics: list[dict[str, Any]]
    example_request: dict[str, Any] = Field(description="a valid body for POST .../execute, built from this query's "
                                                        "own parameter definitions (Tableau parameters at their defaults)")


class ExecuteRequest(_Strict):
    parameters: dict[str, Any] = Field(default_factory=dict,
                                       description="runtime parameter name -> value; omitted names use their defaults. "
                                                   "Accepted names differ per query: see GET /api/queries/{query_id}/"
                                                   "metadata (parameters, example_request)")
    card_id: Optional[str] = Field(None, description="card the result is for (validated against the mapping)")
    limit: Optional[int] = Field(None, description="max rows to return (default and cap come from configuration)")
    offset: int = 0

    # Workbook-neutral example: every query accepts an empty parameter object (all defaults).
    # Query-specific, valid examples are in GET /api/queries/{query_id}/metadata -> example_request.
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"parameters": {}}]})


class ResultColumn(BaseModel):
    name: str
    sql_type: str
    json_type: str
    role: Literal["dimension", "measure"]
    caption: str
    field_instance: str
    hidden: bool = False


class ExecuteResponse(BaseModel):
    query_id: str
    card_id: Optional[str] = None
    workbook_id: str
    worksheet: dict[str, str]
    status: Literal["ok"]
    columns: list[ResultColumn]
    rows: list[list[Any]] = Field(description="row-major values aligned with columns")
    row_count: int
    offset: int
    limit: int
    has_more: bool
    next_offset: Optional[int] = None
    parameters: dict[str, Any] = Field(description="effective bound values, which were supplied and which defaulted")
    filters: list[dict[str, Any]] = Field(description="per filter: active flag and the values bound for it")
    measure_names: list[dict[str, Any]]
    client_side: list[dict[str, Any]]
    data_provenance: dict[str, Any] = Field(description="data label, synthetic flag, file hashes, Tableau snapshot status")
    diagnostics: list[dict[str, Any]]


class DashboardExecuteRequest(_Strict):
    parameters: dict[str, Any] = Field(default_factory=dict, description="common filter / parameter state")
    card_ids: Optional[list[str]] = Field(None, description="subset of cards; default all visualization cards")
    limit: Optional[int] = None

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"parameters": {}}]})


class CardResult(BaseModel):
    card_id: str
    component_id: str
    worksheet: str
    query_id: Optional[str] = None
    ok: bool
    result: Optional[ExecuteResponse] = None
    error: Optional[ErrorDetail] = None


class DashboardExecuteResponse(BaseModel):
    dashboard_id: str
    workbook_id: str
    status: Literal["complete", "partial", "failed"]
    summary: dict[str, int]
    succeeded: list[str]
    failed: list[str]
    parameters: dict[str, Any]
    cards: list[CardResult]


# ---------------------------------------------------------------- Phase 5: chart specifications
class ChartSpecsResponse(BaseModel):
    dashboard_id: str
    workbook_id: str
    spec_version: str
    card_worksheets: dict[str, str] = Field(description="card_id -> worksheet_id (look the spec up in specs)")
    specs: list[ChartSpec] = Field(description="one library-independent ChartSpec per worksheet on the dashboard")
