"""FastAPI application.

Start:  python -m backend            (http://127.0.0.1:8000/docs)
Factory for tests / ASGI servers: create_app(config_path=...)
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import BACKEND_VERSION
from .catalog import Catalog
from .config import DEFAULT_CORS_ORIGINS, Settings, load_settings
from .datasource import DataSourceManager
from .engine import QueryEngine
from .errors import BackendError, ConfigurationError
from .schemas import (
    ActionEntry, CardEntry, CardsResponse, ChartSpecsResponse, ControlEntry, DashboardDetailResponse, DashboardExecuteRequest,
    DashboardExecuteResponse, DashboardListResponse, DashboardSummary, ErrorResponse, ExecuteRequest,
    ExecuteResponse, HealthResponse, QueryMetadataResponse, WorkbookHealth,
)

ERRORS = {s: {"model": ErrorResponse} for s in (404, 422, 424, 500, 503)}

DESCRIPTION = """
Serves dashboards converted from Tableau workbooks (Phases 1-3) and executes their
registry SQL on read-only DuckDB data sources.

* Resolution chain: **dashboard_id → card_id → worksheet_id → query_id → SQL → data source → rows**.
* Runtime filters/parameters are sent as `parameters` (names from the query metadata);
  values are validated and bound, never formatted into SQL. Clients cannot send SQL or paths.
* Every error is `{"error": {"code", "message", "details"}}`.
* `data_provenance.synthetic` is `true` for synthetic test fixtures; no result here has been
  validated against Tableau.
"""


class AppState:
    def __init__(self):
        self.settings: Optional[Settings] = None
        self.catalog: Optional[Catalog] = None
        self.sources: Optional[DataSourceManager] = None
        self.engine: Optional[QueryEngine] = None
        self.config_error: Optional[ConfigurationError] = None

    def require(self) -> QueryEngine:
        if self.engine is None:
            raise self.config_error or ConfigurationError("backend is not configured")
        return self.engine


def create_app(config_path: Optional[str] = None, settings: Optional[Settings] = None) -> FastAPI:
    st = AppState()
    try:
        st.settings = settings or load_settings(config_path)
        st.catalog = Catalog.load(st.settings)
        st.sources = DataSourceManager(st.settings)
        st.engine = QueryEngine(st.settings, st.catalog, st.sources)
    except ConfigurationError as e:
        st.config_error = e

    @asynccontextmanager
    async def lifespan(_app):
        yield
        if st.sources is not None:
            st.sources.close()

    app = FastAPI(title="TWB migrator backend", version=BACKEND_VERSION, description=DESCRIPTION, lifespan=lifespan)
    app.state.backend = st
    # Phase 5: let the browser frontend call the API directly (only the configured origins; no credentials).
    app.add_middleware(CORSMiddleware,
                       allow_origins=st.settings.cors_origins if st.settings else list(DEFAULT_CORS_ORIGINS),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"], allow_credentials=False)
    spec_cache: dict[str, object] = {}

    def chart_specs_for(b):
        if b.id not in spec_cache:
            from vizspec import build_chart_specs
            try:
                spec_cache[b.id] = build_chart_specs(b.workbook, b.queries, b.sql)
            except Exception:  # noqa: BLE001
                raise ConfigurationError(f"chart specifications for workbook {b.id!r} could not be built") from None
        return spec_cache[b.id]

    @app.exception_handler(BackendError)
    async def _backend_error(_req: Request, e: BackendError):
        return JSONResponse(status_code=e.status, content=e.body())

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_req: Request, e: RequestValidationError):
        errs = [{"loc": list(x.get("loc", [])), "msg": x.get("msg"), "type": x.get("type")} for x in e.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request",
                                                                "message": "request body is not valid",
                                                                "details": {"errors": errs}}})

    @app.exception_handler(Exception)
    async def _unexpected(_req: Request, _e: Exception):
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error",
                                                                "message": "unexpected server error", "details": {}}})

    # ------------------------------------------------------------ routes
    @app.get("/health", response_model=HealthResponse, tags=["health"])
    def health():
        if st.config_error is not None:
            return HealthResponse(status="error", version=BACKEND_VERSION,
                                  configuration={"ok": False, "error": st.config_error.message}, workbooks=[])
        cat, s = st.catalog, st.settings
        wbs = []
        for wc in s.workbooks:
            b = cat.bundles.get(wc.id)
            wbs.append(WorkbookHealth(
                workbook_id=wc.id, status="ok" if b else "error", error=cat.errors.get(wc.id),
                problems=cat.error_details.get(wc.id, []),
                dashboards=len(b.mapping.dashboards) if b else 0, queries=len(b.query_by_id) if b else 0,
                data_label=wc.data_label, data_dir_configured=wc.data_dir is not None))
        status = "ok" if wbs and not cat.errors else ("error" if not cat.bundles else "degraded")
        return HealthResponse(status=status, version=BACKEND_VERSION, workbooks=wbs,
                              configuration={"ok": True, "file": s.config_name, "default_limit": s.default_limit,
                                             "max_rows": s.max_rows})

    @app.get("/api/dashboards", response_model=DashboardListResponse, tags=["dashboards"], responses=ERRORS)
    def list_dashboards():
        st.require()
        out = []
        for did, (b, dm) in sorted(st.catalog.dashboards.items(), key=lambda x: (x[1][0].id, x[1][1].dashboard)):
            counts: dict[str, int] = {}
            ready = 0
            for c in dm.cards:
                if c.query_id:
                    k = b.query_by_id[c.query_id].validation.status
                    counts[k] = counts.get(k, 0) + 1
                    ready += bool(st.engine.readiness(c.query_id).get("ready"))
            out.append(DashboardSummary(dashboard_id=did, name=dm.dashboard, workbook_id=b.id,
                                        workbook_file=b.workbook.source.file, source_sha256=b.workbook.source.sha256,
                                        data_label=b.config.data_label, cards=len(dm.cards), query_status=counts,
                                        cards_execution_ready=ready))
        return DashboardListResponse(dashboards=out)

    @app.get("/api/dashboards/{dashboard_id}", response_model=DashboardDetailResponse, tags=["dashboards"],
             responses=ERRORS)
    def get_dashboard(dashboard_id: str):
        st.require()
        b, dm = st.catalog.dashboard(dashboard_id)
        p1 = b.phase1_dashboard(dm.dashboard)
        names = sorted({n for c in dm.cards if c.query_id for n in b.query_by_id[c.query_id].runtime_parameters})
        return DashboardDetailResponse(
            dashboard_id=dashboard_id, name=dm.dashboard, workbook_id=b.id, data_label=b.config.data_label,
            size=p1.size, layout=b.layout_dashboard(dm.dashboard), cards=[c.model_dump() for c in dm.cards],
            controls=dm.controls, actions=dm.actions, parameters=[b.params[n] for n in names])

    @app.get("/api/dashboards/{dashboard_id}/cards", response_model=CardsResponse, tags=["dashboards"],
             responses=ERRORS)
    def get_cards(dashboard_id: str):
        eng = st.require()
        b, dm = st.catalog.dashboard(dashboard_id)
        lay = b.layout_dashboard(dm.dashboard)
        q2cards: dict[str, list[str]] = {}
        for c in dm.cards:
            q2cards.setdefault(c.query_id or "", []).append(c.card_id)
        cards = []
        for c in dm.cards:
            comp = lay.components.get(c.component_id)
            q = b.query_by_id.get(c.query_id) if c.query_id else None
            ready = eng.readiness(c.query_id) if q else {"ready": False, "tables": []}
            blocked = ([f"unsupported: {u}" for u in q.unsupported] if q and q.unsupported else
                       [f"{t['state']}: {t['table']}" for t in ready.get("tables", []) if t["state"] != "loaded"])
            cards.append(CardEntry(
                card_id=c.card_id, component_id=c.component_id,
                component_type=comp.component_type if comp else "visualization",
                label=comp.label if comp else c.worksheet, worksheet=c.worksheet, worksheet_id=c.worksheet_id,
                query_id=c.query_id, pixels_snapped=comp.geometry.pixels_snapped if comp else None,
                layout_ref=c.layout_ref, metadata_status=q.validation.status if q else None,
                highest_level=q.validation.highest_level if q else None, execution_ready=bool(ready.get("ready")),
                blocked_by=blocked, output_schema=[o.model_dump() for o in q.output_schema] if q else []))
        controls = []
        for ctl in dm.controls:
            comp = lay.components.get(ctl.component_id)
            controls.append(ControlEntry(
                component_id=ctl.component_id, component_type=ctl.component_type, label=comp.label if comp else None,
                filter_id=ctl.filter_id, parameter_id=ctl.parameter_id,
                runtime_parameters=[b.params[n] for n in ctl.runtime_parameters],
                affects_query_ids=ctl.affects_query_ids,
                affects_card_ids=sorted(x for qid in ctl.affects_query_ids for x in q2cards.get(qid, []))))
        actions = [ActionEntry(action=a.action, caption=a.caption, source_card_ids=a.source_card_ids,
                               runtime_parameters=[b.params[n] for n in a.runtime_parameters],
                               target_query_ids=a.target_query_ids, auto_clear=a.auto_clear,
                               target_card_ids=sorted(x for qid in a.target_query_ids for x in q2cards.get(qid, [])))
                   for a in dm.actions]
        return CardsResponse(dashboard_id=dashboard_id, workbook_id=b.id, cards=cards, controls=controls,
                             actions=actions)

    @app.get("/api/queries/{query_id}/metadata", response_model=QueryMetadataResponse, tags=["queries"],
             responses=ERRORS)
    def query_metadata(query_id: str):
        return st.require().metadata(query_id)

    @app.post("/api/queries/{query_id}/execute", response_model=ExecuteResponse, tags=["queries"], responses=ERRORS)
    def execute_query(query_id: str, body: ExecuteRequest):
        return st.require().execute(query_id, body.parameters, body.limit, body.offset, body.card_id)

    @app.post("/api/dashboards/{dashboard_id}/execute", response_model=DashboardExecuteResponse,
              tags=["dashboards"], responses=ERRORS)
    def execute_dashboard(dashboard_id: str, body: DashboardExecuteRequest):
        return st.require().execute_dashboard(dashboard_id, body.parameters, body.card_ids, body.limit)

    @app.get("/api/dashboards/{dashboard_id}/chart-specs", response_model=ChartSpecsResponse, tags=["dashboards"],
             responses=ERRORS)
    def chart_specs(dashboard_id: str):
        """Phase 5: library-independent ChartSpecs (chart kind + evidence, bindings, styles) for each card."""
        st.require()
        b, dm = st.catalog.dashboard(dashboard_id)
        doc = chart_specs_for(b)
        by_ws = {s.worksheet_id: s for s in doc.specs}
        wanted = [c.worksheet_id for c in dm.cards if c.worksheet_id in by_ws]
        return ChartSpecsResponse(dashboard_id=dashboard_id, workbook_id=b.id, spec_version=doc.schema_version,
                                  card_worksheets={c.card_id: c.worksheet_id for c in dm.cards},
                                  specs=[by_ws[w] for w in dict.fromkeys(wanted)])

    return app


def app_from_env() -> FastAPI:
    """ASGI factory: reads the config from TWB_BACKEND_CONFIG or ./backend_config.json."""
    return create_app()
