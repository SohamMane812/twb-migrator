"""Phase 3 IR: Query Objects, SQL specifications, card mapping, diagnostics.

Separation of concerns
----------------------
* ``QueryObject``  - *what* data a worksheet needs (static, data-only).
* ``SqlQuery``     - the generated SQL text + its runtime parameter specs.
* runtime values   - supplied per request and validated by ``compiler.bindings``;
                     never baked into SQL text.
* ``QueryMapping`` - dashboard card / control / action  ->  query ids.

Confidence levels are tracked separately because they mean different things:
metadata_extracted < sql_generated < sql_syntax_validated < sql_schema_bound
< sql_execution_validated < results_validated_against_tableau.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import Field

from extractor.schema import IRModel, SourceFile, SourceRef

QUERY_SCHEMA_VERSION = "0.3.0"
SQL_DIALECT = "duckdb"

CONFIDENCE_LEVELS = (
    "metadata_extracted",
    "sql_generated",
    "sql_syntax_validated",
    "sql_schema_bound",
    "sql_execution_validated",
    "results_validated_against_tableau",
)

QueryStatus = Literal["executable", "blocked_missing_data", "unsupported"]


class SourceColumn(IRModel):
    name: str  # physical column name
    tableau_datatype: Optional[str] = None
    sql_type: Optional[str] = None
    collation: dict[str, str] = Field(default_factory=dict)


class SourceTable(IRModel):
    object_id: str  # Tableau logical object id (stable)
    tableau_name: str  # e.g. "orders.csv" (the file name the workbook expects)
    sql_name: str  # identifier the SQL uses; the data adapter must load the table under this name
    relation_type: Literal["table", "text"] = "table"
    custom_sql: Optional[str] = None  # verbatim Tableau custom SQL (relation_type == "text")
    custom_sql_dialect: Optional[str] = None  # the original connection class
    declared_location: Optional[str] = None
    data_availability: str = "unknown"
    text_format: dict[str, str] = Field(default_factory=dict)
    columns: list[SourceColumn] = Field(default_factory=list)
    source: SourceRef


class FieldDependency(IRModel):
    key: str  # [datasource].[field]
    caption: Optional[str] = None
    kind: Literal["physical", "calculation", "group", "table_count", "parameter"]
    table_object_id: Optional[str] = None
    column: Optional[str] = None
    datatype: Optional[str] = None
    via: list[str] = Field(default_factory=list)  # calculations through which it is required


class Dimension(IRModel):
    output_name: str
    caption: str
    field_instance: str  # Tableau column-instance, e.g. [ds].[tmn:date:qk]
    base_field: str
    derivation: Optional[str] = None
    role_type: Optional[str] = None  # nominal / ordinal / quantitative (continuous)
    sql: str
    used_in: list[str] = Field(default_factory=list)  # rows, cols, encoding:lod, ...


class Measure(IRModel):
    output_name: str
    caption: str
    field_instance: str
    base_field: str
    aggregation: str  # AVG / SUM / COUNT / COUNT_ROWS / COUNTD / MIN / MAX / MEDIAN / AGG
    sql: str
    hidden: bool = False  # needed only for sorting
    used_in: list[str] = Field(default_factory=list)


class Aggregation(IRModel):
    output_name: str
    function: str
    input: str  # field key or "*"


class CalculatedExpression(IRModel):
    field: str  # [datasource].[Calculation_...]
    caption: Optional[str] = None
    calc_class: Optional[str] = None
    formula: Optional[str] = None
    translator: str
    status: Literal["translated", "unsupported"]
    sql: Optional[str] = None
    is_aggregate: bool = False
    parameters: list[str] = Field(default_factory=list)  # runtime parameter names
    references: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    reason: Optional[str] = None
    source: Optional[SourceRef] = None


class JoinSpec(IRModel):
    join_id: str
    kind: Literal["physical_join", "relationship_left_join", "relationship_semi_join"]
    left_table: str  # sql_name
    right_table: str
    on_sql: str
    tableau_join_type: Optional[str] = None
    applied: Literal["always", "when_filter_active"] = "always"
    for_filters: list[str] = Field(default_factory=list)
    declared_cardinality: dict[str, dict[str, str]] = Field(default_factory=dict)
    validated: bool = False
    notes: list[str] = Field(default_factory=list)
    source: Optional[SourceRef] = None


class RuntimeParameter(IRModel):
    name: str  # SQL placeholder name ($name)
    kind: Literal["tableau_parameter", "filter_values", "filter_all", "range_min", "range_max",
                  "action_values", "action_active"]
    sql_type: str  # DuckDB type the placeholder is cast to
    default: Any = None
    allowed_values: Optional[list[Any]] = None
    nullable: bool = False
    owner: str  # parameter_id / filter_id / action name
    description: str = ""


class FilterSpec(IRModel):
    filter_id: str  # Phase 1 filter id, or the action name for action filters
    kind: Literal["categorical", "date_range", "quantitative_range", "action", "measure_names"]
    scope: Literal["datasource", "worksheet", "action"]
    field_instance: str
    field_caption: Optional[str] = None
    sql_expression: Optional[str] = None  # expression the predicate tests
    predicate_sql: Optional[str] = None  # full WHERE fragment with placeholders
    via_relationship: Optional[str] = None  # join_id when the field lives in a related table
    runtime_parameters: list[str] = Field(default_factory=list)
    default: dict[str, Any] = Field(default_factory=dict)
    include_nulls: Optional[bool] = None
    action_source_worksheet: Optional[str] = None
    status: Literal["compiled", "static", "unsupported"] = "compiled"
    reason: Optional[str] = None
    source: Optional[SourceRef] = None


class SortSpec(IRModel):
    output_name: str
    direction: Literal["ASC", "DESC"]
    origin: Literal["shelf-sort", "default-ascending"]
    source: Optional[SourceRef] = None


class OutputColumn(IRModel):
    name: str
    role: Literal["dimension", "measure"]
    sql_type: Optional[str] = None
    caption: str
    field_instance: str
    hidden: bool = False
    semantic_role: Optional[str] = None


class MeasureNamesEntry(IRModel):
    output_name: str
    measure_names_member: str
    caption: str
    order: int


class ClientSideRequirement(IRModel):
    kind: Literal["geocode"]
    output_column: str
    semantic_role: Optional[str] = None
    generated_fields: list[str] = Field(default_factory=list)
    note: str


class Validation(IRModel):
    metadata_extracted: bool = True
    sql_generated: bool = False
    sql_syntax_validated: bool = False  # SQLGlot parses and re-renders it in the dialect
    sql_schema_bound: bool = False  # DuckDB binds it against empty tables built from the declared schema
    sql_execution_validated: bool = False  # executed against data
    execution_data: Optional[Literal["user-supplied", "synthetic-fixture"]] = None
    results_validated_against_tableau: bool = False
    highest_level: str = "metadata_extracted"
    status: QueryStatus = "blocked_missing_data"
    blockers: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class QueryObject(IRModel):
    query_id: str
    worksheet_id: str
    worksheet_name: str
    datasource_id: str
    datasource_caption: Optional[str] = None
    source_tables: list[SourceTable]
    base_table: Optional[str] = None
    required_columns: list[str]  # sql_table.column
    field_dependencies: list[FieldDependency]
    dimensions: list[Dimension]
    measures: list[Measure]
    aggregations: list[Aggregation]
    calculated_expressions: list[CalculatedExpression]
    joins: list[JoinSpec]
    filters: list[FilterSpec]
    runtime_parameters: list[str]  # names; specs live in sql_queries.json
    sort: list[SortSpec]
    measure_names: list[MeasureNamesEntry] = Field(default_factory=list)
    client_side: list[ClientSideRequirement] = Field(default_factory=list)
    output_schema: list[OutputColumn]
    sql_id: Optional[str] = None
    dialect: str = SQL_DIALECT
    source_refs: dict[str, SourceRef]
    validation: Validation
    warnings: list[str] = Field(default_factory=list)  # diagnostic codes
    unsupported: list[str] = Field(default_factory=list)  # human-readable reasons


class SqlQuery(IRModel):
    sql_id: str
    query_id: str
    dialect: str = SQL_DIALECT
    sql: Optional[str] = None  # parameterized; values are bound at runtime, never concatenated
    sql_sha256: Optional[str] = None
    parameters: list[RuntimeParameter] = Field(default_factory=list)
    default_bindings: dict[str, Any] = Field(default_factory=dict)
    display_sql_with_defaults: Optional[str] = None  # human-readable only; not for execution


class QueryDocument(IRModel):
    schema_version: str = QUERY_SCHEMA_VERSION
    generator: str
    phase1_schema_version: str
    phase2_schema_version: Optional[str] = None
    source: SourceFile
    queries: list[QueryObject]


class SqlDocument(IRModel):
    schema_version: str = QUERY_SCHEMA_VERSION
    source: SourceFile
    dialect: str = SQL_DIALECT
    parameters: list[RuntimeParameter]  # shared registry: one spec per placeholder name
    queries: list[SqlQuery]


class CardMapping(IRModel):
    card_id: str  # <dashboard uuid or name>/<zone id>
    component_id: str
    worksheet: str
    worksheet_id: str
    query_id: Optional[str] = None
    layout_ref: str  # pointer into dashboard_layout.json
    worksheet_ref: str  # pointer into worksheets.json


class ControlMapping(IRModel):
    component_id: str
    component_type: str
    filter_id: Optional[str] = None
    parameter_id: Optional[str] = None
    runtime_parameters: list[str]
    affects_query_ids: list[str]


class ActionMapping(IRModel):
    action: str
    caption: Optional[str] = None
    source_worksheet: Optional[str] = None
    source_card_ids: list[str]
    runtime_parameters: list[str]
    target_query_ids: list[str]
    auto_clear: Optional[bool] = None


class DashboardMapping(IRModel):
    dashboard: str
    dashboard_id: str
    cards: list[CardMapping]
    controls: list[ControlMapping]
    actions: list[ActionMapping]


class QueryMapping(IRModel):
    schema_version: str = QUERY_SCHEMA_VERSION
    source: SourceFile
    dashboards: list[DashboardMapping]
    worksheets_without_cards: list[str] = Field(default_factory=list)


class QueryDiagnostic(IRModel):
    code: str
    severity: Literal["info", "warning", "error", "blocker"]
    subject: str
    message: str
    query_id: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)
    source: Optional[SourceRef] = None


class QueryDiagnostics(IRModel):
    schema_version: str = QUERY_SCHEMA_VERSION
    source: SourceFile
    summary: dict[str, Any]
    diagnostics: list[QueryDiagnostic]
