"""Workbook catalog: loads Phase 1-3 JSON with the existing Pydantic models and
indexes the resolution chain

    dashboard_id -> card_id -> worksheet_id -> query_id -> SQL definition -> datasource -> source tables

There is no hand-maintained mapping: every link comes from query_mapping.json,
query_objects.json and sql_queries.json, and the files are cross-checked
(same source TWB hash, ids resolve, SQL hashes match) before a workbook is served.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from compiler.query_schema import (
    CardMapping, DashboardMapping, QueryDiagnostics, QueryDocument, QueryMapping, QueryObject, RuntimeParameter,
    SqlDocument, SqlQuery,
)
from extractor.layout_schema import LayoutDashboard, LayoutDocument
from extractor.schema import Dashboard, SourceFile, Workbook

from .config import Settings, WorkbookConfig
from .errors import ConfigurationError, UnknownCard, UnknownDashboard, UnknownQuery

REQUIRED_FILES = ("workbook.json", "dashboard.json", "dashboard_layout.json", "query_objects.json",
                  "query_mapping.json", "sql_queries.json", "query_diagnostics.json")


class _DashboardFile(BaseModel):
    """dashboard.json is a Phase 1 split file: a header plus the dashboards list."""

    model_config = ConfigDict(extra="forbid")
    schema_version: str
    generator: str
    source: SourceFile
    dashboards: list[Dashboard]


@dataclass
class WorkbookBundle:
    config: WorkbookConfig
    workbook: Workbook
    layout: LayoutDocument
    queries: QueryDocument
    mapping: QueryMapping
    sql: SqlDocument
    diagnostics: QueryDiagnostics
    query_by_id: dict[str, QueryObject] = field(default_factory=dict)
    sql_by_query: dict[str, SqlQuery] = field(default_factory=dict)
    params: dict[str, RuntimeParameter] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.config.id

    def layout_dashboard(self, name: str) -> Optional[LayoutDashboard]:
        return next((d for d in self.layout.dashboards if d.name == name), None)

    def phase1_dashboard(self, name: str) -> Optional[Dashboard]:
        return next((d for d in self.workbook.dashboards if d.name == name), None)

    def extract_snapshot(self, datasource_id: str) -> Optional[str]:
        ds = next((d for d in self.workbook.datasources if d.datasource_id == datasource_id), None)
        return ds.extract.update_time if ds and ds.extract and ds.extract.enabled else None


class Catalog:
    def __init__(self):
        self.bundles: dict[str, WorkbookBundle] = {}
        self.errors: dict[str, str] = {}
        self.error_details: dict[str, list[str]] = {}
        self.dashboards: dict[str, tuple[WorkbookBundle, DashboardMapping]] = {}
        self.queries: dict[str, WorkbookBundle] = {}
        self.cards: dict[str, tuple[WorkbookBundle, DashboardMapping, CardMapping]] = {}

    # ------------------------------------------------------------------
    @classmethod
    def load(cls, settings: Settings) -> "Catalog":
        cat = cls()
        for wc in settings.workbooks:
            try:
                b = _load_bundle(wc)
                cat._register(b)
            except ConfigurationError as e:
                cat.errors[wc.id] = e.message
                d = e.details
                cat.error_details[wc.id] = [str(x) for x in d.get("problems", [])] + \
                    ([f"missing files: {d['missing_files']}"] if "missing_files" in d else []) + \
                    ([f"ids already served: {d['ids']}"] if "ids" in d else [])
        return cat

    def _register(self, b: WorkbookBundle) -> None:
        clashes = [d.dashboard_id for d in b.mapping.dashboards if d.dashboard_id in self.dashboards]
        clashes += [q for q in b.query_by_id if q in self.queries]
        if clashes:
            raise ConfigurationError(f"workbook {b.id!r} reuses ids already served by another workbook",
                                     {"ids": sorted(set(clashes))})
        self.bundles[b.id] = b
        for d in b.mapping.dashboards:
            self.dashboards[d.dashboard_id] = (b, d)
            for c in d.cards:
                self.cards[c.card_id] = (b, d, c)
        for q in b.query_by_id:
            self.queries[q] = b

    # ------------------------------------------------------------------
    def dashboard(self, dashboard_id: str) -> tuple[WorkbookBundle, DashboardMapping]:
        try:
            return self.dashboards[dashboard_id]
        except KeyError:
            raise UnknownDashboard(f"no dashboard with id {dashboard_id!r}",
                                   {"known_dashboard_ids": sorted(self.dashboards)}) from None

    def query(self, query_id: str) -> tuple[WorkbookBundle, QueryObject, SqlQuery]:
        b = self.queries.get(query_id)
        if b is None:
            raise UnknownQuery(f"no query with id {query_id!r}")
        return b, b.query_by_id[query_id], b.sql_by_query[query_id]

    def card(self, card_id: str, dashboard_id: Optional[str] = None):
        hit = self.cards.get(card_id)
        if hit is None or (dashboard_id is not None and hit[1].dashboard_id != dashboard_id):
            raise UnknownCard(f"no card with id {card_id!r}" + (f" on dashboard {dashboard_id!r}" if dashboard_id else ""))
        return hit

    def cards_for_query(self, query_id: str) -> list[str]:
        return [cid for cid, (_, _, c) in self.cards.items() if c.query_id == query_id]


# --------------------------------------------------------------------------
def _read(model, path, name):
    try:
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigurationError(f"{name} is missing from the workbook output folder") from None
    except (ValidationError, ValueError) as e:
        n = len(e.errors()) if isinstance(e, ValidationError) else 1
        raise ConfigurationError(f"{name} does not match its schema ({n} problem(s)); regenerate the outputs") from None


def _load_bundle(wc: WorkbookConfig) -> WorkbookBundle:
    out = wc.output_dir
    if not out.is_dir():
        raise ConfigurationError(f"output folder for workbook {wc.id!r} does not exist; run the extractor and compiler")
    missing = [f for f in REQUIRED_FILES if not (out / f).is_file()]
    if missing:
        raise ConfigurationError(f"workbook {wc.id!r} is missing {missing}; run the Phase 1-3 pipeline",
                                 {"missing_files": missing})
    wb = _read(Workbook, out / "workbook.json", "workbook.json")
    dfile = _read(_DashboardFile, out / "dashboard.json", "dashboard.json")
    layout = _read(LayoutDocument, out / "dashboard_layout.json", "dashboard_layout.json")
    qdoc = _read(QueryDocument, out / "query_objects.json", "query_objects.json")
    mapping = _read(QueryMapping, out / "query_mapping.json", "query_mapping.json")
    sdoc = _read(SqlDocument, out / "sql_queries.json", "sql_queries.json")
    diags = _read(QueryDiagnostics, out / "query_diagnostics.json", "query_diagnostics.json")

    shas = {"workbook.json": wb.source.sha256, "dashboard.json": dfile.source.sha256,
            "dashboard_layout.json": layout.source.sha256, "query_objects.json": qdoc.source.sha256,
            "query_mapping.json": mapping.source.sha256, "sql_queries.json": sdoc.source.sha256,
            "query_diagnostics.json": diags.source.sha256}
    if len(set(shas.values())) != 1:
        raise ConfigurationError(f"workbook {wc.id!r}: output files come from different TWB files; regenerate them",
                                 {"source_sha256": {k: v[:12] for k, v in shas.items()}})
    if dfile.dashboards != wb.dashboards:
        raise ConfigurationError(f"workbook {wc.id!r}: dashboard.json disagrees with workbook.json")

    b = WorkbookBundle(config=wc, workbook=wb, layout=layout, queries=qdoc, mapping=mapping, sql=sdoc, diagnostics=diags)
    b.query_by_id = {q.query_id: q for q in qdoc.queries}
    sql_by_id = {s.sql_id: s for s in sdoc.queries}
    b.params = {p.name: p for p in sdoc.parameters}
    problems = []
    for q in qdoc.queries:
        s = next((x for x in sdoc.queries if x.query_id == q.query_id), None)
        if s is None:
            problems.append(f"query {q.query_id} has no SQL entry")
            continue
        b.sql_by_query[q.query_id] = s
        if q.sql_id and q.sql_id not in sql_by_id:
            problems.append(f"query {q.query_id} points to unknown sql_id {q.sql_id}")
        if s.sql is not None and hashlib.sha256(s.sql.encode("utf-8")).hexdigest() != s.sql_sha256:
            problems.append(f"SQL for {q.query_id} does not match its recorded sha256")
        if not set(q.runtime_parameters) <= set(b.params):
            problems.append(f"query {q.query_id} uses parameters missing from the registry")
    for d in mapping.dashboards:
        if b.phase1_dashboard(d.dashboard) is None or b.layout_dashboard(d.dashboard) is None:
            problems.append(f"dashboard {d.dashboard!r} missing from workbook.json or dashboard_layout.json")
        for c in d.cards:
            if c.query_id and c.query_id not in b.query_by_id:
                problems.append(f"card {c.card_id} maps to unknown query {c.query_id}")
    if problems:
        raise ConfigurationError(f"workbook {wc.id!r}: inconsistent outputs", {"problems": problems})
    return b
