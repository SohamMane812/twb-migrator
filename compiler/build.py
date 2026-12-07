"""Phase 3 orchestration: Phase 1 IR (+ Phase 2 layout) -> query objects, SQL,
card mapping and diagnostics."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

from extractor.schema import Workbook

from .bindings import bind
from .query_planner import ParamRegistry, WorksheetPlanner, aggregations, output_schema
from .query_schema import (
    CONFIDENCE_LEVELS, ActionMapping, CardMapping, ControlMapping, DashboardMapping, QueryDiagnostic,
    QueryDiagnostics, QueryDocument, QueryMapping, QueryObject, SqlDocument, SqlQuery, Validation,
)
from .sql_compiler import display_sql, render, sha256
from .symbols import SymbolTable, sanitize
from .validation import execute, schema_bind, syntax_check

GENERATOR = "twb-migrator/compiler 0.3.0"
PHASE1_FLAGS_CARRIED = {"BIN_COVERAGE_UNCERTAIN": "warning", "BIN_CASE_VARIANTS": "info",
                        "UNUSUAL_WHITESPACE": "warning", "SEMANTIC_ROLE_MISMATCH": "warning"}
OUTPUT_FILES = ("query_objects.json", "query_mapping.json", "sql_queries.json", "query_diagnostics.json")


def _ids(ws) -> tuple[str, str]:
    if ws.uuid:
        return ws.uuid, f"q_{ws.uuid}"
    h = hashlib.sha1(ws.name.encode("utf-8")).hexdigest()[:12]
    return f"name:{ws.name}", f"q_name_{h}"


def build_queries(wb: Workbook, layout: Optional[Any] = None, data_dir: Optional[Path] = None,
                  date_format: Optional[str] = None, execution_data: str = "user-supplied"):
    st = SymbolTable(wb)
    reg = ParamRegistry()
    planner = WorksheetPlanner(wb, st, reg)
    diags: list[QueryDiagnostic] = []
    queries: list[QueryObject] = []
    sqls: list[SqlQuery] = []

    _workbook_diagnostics(wb, diags)

    for ws in wb.worksheets:
        ws_id, qid = _ids(ws)
        plan = planner.plan(ws, qid)
        diags += plan.diags
        v = Validation()
        sql = None
        sql_id = f"sql_{qid[2:]}"
        specs = [reg.params[n] for n in plan.params_used]
        if not plan.unsupported:
            sql = render(plan)
            v.sql_generated = True
            ok, err = syntax_check(sql)
            v.sql_syntax_validated = ok
            if not ok:
                diags.append(QueryDiagnostic(code="SQL_SYNTAX_INVALID", severity="error", subject=f"worksheet:{ws.name}",
                                             message=err or "", query_id=qid))
        qo = QueryObject(
            query_id=qid, worksheet_id=ws_id, worksheet_name=ws.name, datasource_id=plan.datasource,
            datasource_caption=st.datasources[plan.datasource].caption if plan.datasource in st.datasources else None,
            source_tables=plan.source_tables, base_table=plan.base_table,
            required_columns=sorted({f"{st.table(plan.datasource, d.table_object_id).sql_name}.{d.column}"
                                     for d in plan.field_deps.values() if d.kind == "physical" and d.table_object_id
                                     and st.table(plan.datasource, d.table_object_id)}),
            field_dependencies=list(plan.field_deps.values()), dimensions=[d for d, _ in plan.dims],
            measures=[m for m, _ in plan.measures], aggregations=aggregations(plan),
            calculated_expressions=plan.calcs, joins=[j for j, _ in plan.joins], filters=[f for f, _ in plan.filters],
            runtime_parameters=list(plan.params_used), sort=plan.sort, measure_names=plan.measure_names,
            client_side=plan.client_side, output_schema=output_schema(plan, st), sql_id=sql_id if sql else None,
            source_refs=_refs(ws, plan, st), validation=v,
            warnings=sorted({d.code for d in plan.diags if d.severity in ("warning", "info")}),
            unsupported=list(plan.unsupported))

        if sql and v.sql_syntax_validated:
            b = schema_bind(qo, sql, specs)
            v.sql_schema_bound = b["ok"]
            v.details["schema_bind"] = {k: b[k] for k in b if k != "ok"}
            if b["ok"]:
                types = dict(b["columns"])
                if [c for c, _ in b["columns"]] != [c.name for c in qo.output_schema]:
                    diags.append(QueryDiagnostic(code="OUTPUT_SCHEMA_MISMATCH", severity="error",
                                                 subject=f"worksheet:{ws.name}", query_id=qid,
                                                 message="bound result columns differ from the output schema"))
                for c in qo.output_schema:
                    c.sql_type = types.get(c.name)
            else:
                diags.append(QueryDiagnostic(code="SQL_SCHEMA_BIND_FAILED", severity="warning",
                                             subject=f"worksheet:{ws.name}", query_id=qid, message=b["reason"]))
            if data_dir is not None and v.sql_schema_bound:
                r = execute(qo, sql, specs, Path(data_dir), date_format=date_format)
                v.sql_execution_validated = r["ok"]
                v.details["execution"] = {k: r[k] for k in r if k not in ("ok", "rows")}
                if r["ok"]:
                    v.execution_data = execution_data
                else:
                    diags.append(QueryDiagnostic(code="SQL_EXECUTION_FAILED", severity="warning",
                                                 subject=f"worksheet:{ws.name}", query_id=qid, message=r["reason"]))
        _finalize_validation(qo, wb)
        queries.append(qo)
        sqls.append(SqlQuery(sql_id=sql_id, query_id=qid, sql=sql, sql_sha256=sha256(sql) if sql else None,
                             parameters=specs, default_bindings=_jsonable(bind(specs)) if sql else {},
                             display_sql_with_defaults=display_sql(sql, {s.name: s for s in specs}, {}) if sql else None))

    _collation_diagnostics(queries, st, diags)
    src = wb.source
    qdoc = QueryDocument(generator=GENERATOR, phase1_schema_version=wb.schema_version,
                         phase2_schema_version=getattr(layout, "schema_version", None), source=src, queries=queries)
    sdoc = SqlDocument(source=src, parameters=sorted(reg.params.values(), key=lambda p: p.name), queries=sqls)
    mapping = build_mapping(wb, layout, queries, reg)
    summary = _summary(queries, diags)
    return qdoc, sdoc, mapping, QueryDiagnostics(source=src, summary=summary, diagnostics=diags)


# --------------------------------------------------------------------------
def _refs(ws, plan, st) -> dict:
    refs = {"worksheet": ws.source, "rows": ws.source, "cols": ws.source}
    for i, p in enumerate(ws.panes):
        refs[f"pane:{p.pane_id or i}"] = p.source
    for c in plan.calcs:
        if c.source:
            refs[f"calc:{c.field}"] = c.source
    for f, _ in plan.filters:
        if f.source:
            refs[f"filter:{f.filter_id}"] = f.source
    for t in plan.source_tables:
        refs[f"table:{t.sql_name}"] = t.source
    for j, _ in plan.joins:
        if j.source:
            refs[f"join:{j.join_id}"] = j.source
    for s in ws.sorts:
        refs.setdefault(f"sort:{s.kind}", s.source)
    return refs


def _finalize_validation(q: QueryObject, wb: Workbook) -> None:
    v = q.validation
    levels = [getattr(v, k) for k in CONFIDENCE_LEVELS]
    highest = "metadata_extracted"
    for k, ok in zip(CONFIDENCE_LEVELS, levels):
        if not ok:
            break
        highest = k
    v.highest_level = highest
    if q.unsupported:
        v.status = "unsupported"
        v.blockers = [f"unsupported: {u}" for u in q.unsupported]
        return
    if v.sql_execution_validated:
        v.status = "executable"
    else:
        v.status = "blocked_missing_data"
        custom = [t.tableau_name for t in q.source_tables if t.relation_type == "text"]
        files = [t.tableau_name for t in q.source_tables if t.relation_type == "table"]
        if custom:
            v.blockers.append(f"the original database is required: custom SQL {custom} reads tables outside the "
                              "workbook metadata")
        elif files:
            v.blockers.append(f"source data not supplied: {files}")
    v.blockers.append("no Tableau output (rendered values or extract) is available to compare results against")
    if not v.sql_schema_bound:
        v.blockers.append("SQL not bound against the declared schema (see query_diagnostics.json)")


def _workbook_diagnostics(wb: Workbook, diags: list) -> None:
    custom = [(ds.datasource_id, t.name) for ds in wb.datasources for t in ds.tables if t.relation_type == "text"]
    if custom:
        diags.append(QueryDiagnostic(code="CUSTOM_SQL_FOUND", severity="info", subject="workbook",
                                     message=f"Custom SQL relations found and preserved verbatim: {custom}"))
    else:
        diags.append(QueryDiagnostic(code="CUSTOM_SQL_NONE", severity="info", subject="workbook",
                                     message="No custom SQL relations in any datasource; every query is "
                                             "reconstructed from worksheet and datasource metadata. Tableau's "
                                             "runtime SQL is not stored in a TWB."))
    for ds in wb.datasources:
        if ds.is_parameters:
            continue
        for t in ds.tables:
            if t.data_availability == "not_embedded":
                diags.append(QueryDiagnostic(code="SOURCE_DATA_MISSING", severity="blocker", subject=f"table:{t.name}",
                                             message=f"{t.name} is not in the workbook (declared at "
                                                     f"{t.declared_location}); queries cannot execute until it is "
                                                     "supplied with --data-dir.", source=t.source))
            if t.text_format.get("locale"):
                diags.append(QueryDiagnostic(code="TEXT_FILE_LOCALE", severity="warning", subject=f"table:{t.name}",
                                             message=f"Tableau reads {t.name} with locale {t.text_format['locale']!r}; "
                                                     "dates must be parsed the same way when the file is loaded "
                                                     "(use --date-format if auto-detection differs).", source=t.source))
        if ds.extract and ds.extract.enabled:
            diags.append(QueryDiagnostic(code="TABLEAU_USED_EXTRACT", severity="warning",
                                         subject=f"datasource:{ds.datasource_id}",
                                         message=f"Tableau rendered from an extract refreshed {ds.extract.update_time}; "
                                                 "results can only be compared with Tableau against that snapshot.",
                                         source=ds.extract.source))
        for r in ds.relationships:
            declared = (set(r.left_endpoint) | set(r.right_endpoint)) - {"object-id"}
            diags.append(QueryDiagnostic(
                code="RELATIONSHIP_CARDINALITY_UNDECLARED" if not declared else "RELATIONSHIP_CARDINALITY_DECLARED",
                severity="warning" if not declared else "info",
                subject=f"relationship:{r.left_table}.{r.left_field}={r.right_table}.{r.right_field}",
                message=("No unique-key / guaranteed-value options are declared, so neither key uniqueness nor "
                         "referential integrity is known. Check with the data: is the related key unique, and do "
                         "all base keys match?") if not declared else f"Declared options: {sorted(declared)}",
                source=r.source))
    for f in wb.flags:
        if f.code in PHASE1_FLAGS_CARRIED:
            diags.append(QueryDiagnostic(code=f.code, severity=PHASE1_FLAGS_CARRIED[f.code], subject=f.subject,
                                         message=f.message, details={"origin": "phase1"}, source=f.source))


def _collation_diagnostics(queries, st: SymbolTable, diags: list) -> None:
    """Every field compared exactly (group members, categorical/action filters, relationship keys)."""
    from extractor.parse_workbook import parse_field_ref
    uses: dict[str, set] = {}

    def add(sym, what):
        if sym is not None:
            uses.setdefault(sym.key, set()).add(what)

    for q in queries:
        ds = q.datasource_id
        for c in q.calculated_expressions:
            if c.calc_class == "categorical-bin":
                for r in c.references:
                    add(st.symbols.get(r), f"group {c.caption}")
        for f in q.filters:
            if f.kind in ("categorical", "action") and f.status == "compiled":
                ref = parse_field_ref(f.field_instance, default_datasource=ds)
                add(st.resolve(ref.datasource or ds, ref.field if ref.derivation_code else ref.instance),
                    f"{'action' if f.kind == 'action' else 'filter'} {f.field_caption}")
        if q.joins:
            for r in st.datasources[ds].relationships:
                for fld in (r.left_field, r.right_field):
                    add(st.resolve_formula_ref(ds, fld or ""), f"relationship {r.left_field}={r.right_field}")
    for key in sorted(uses):
        sym = st.symbols[key]
        if not sym.collation:
            continue
        diags.append(QueryDiagnostic(code="COLLATION_SEMANTICS_UNVERIFIED", severity="warning",
                                     subject=f"field:{sym.key}",
                                     message=f"{sym.caption} is compared exactly (case- and whitespace-sensitive) in "
                                             f"{sorted(uses[key])}. Tableau's collation {sym.collation} is not documented; "
                                             "if it is case-insensitive, Tableau could match more values."))


def _summary(queries, diags) -> dict:
    return {
        "queries": len(queries),
        "by_status": {s: sum(1 for q in queries if q.validation.status == s)
                      for s in ("executable", "blocked_missing_data", "unsupported")},
        "levels": {q.worksheet_name: {k: getattr(q.validation, k) for k in CONFIDENCE_LEVELS} for q in queries},
        "diagnostics_by_severity": {s: sum(1 for d in diags if d.severity == s)
                                    for s in ("blocker", "error", "warning", "info")},
    }


def _jsonable(d: dict) -> dict:
    import datetime as dt
    return {k: (v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v) for k, v in d.items()}


# --------------------------------------------------------------------------
def build_mapping(wb: Workbook, layout, queries: list[QueryObject], reg: ParamRegistry) -> QueryMapping:
    q_by_ws = {q.worksheet_name: q for q in queries}
    ws_index = {w.name: i for i, w in enumerate(wb.worksheets)}
    dashboards = []
    on_cards = set()
    for di, d in enumerate(wb.dashboards):
        did = d.uuid or f"name:{d.name}"
        comps = None
        if layout is not None:
            ld = next((x for x in layout.dashboards if x.name == d.name), None)
            comps = ld.components if ld else None
        cards, controls = [], []
        items = comps.values() if comps is not None else None
        if items is None:  # Phase 2 layout not supplied: use Phase 1 zones
            items = []
            for z in d.zones.values():
                items.append(_ZoneView(z))
        for c in items:
            ctype = c.component_type
            if ctype == "visualization" and c.content.worksheet in ws_index:
                q = q_by_ws.get(c.content.worksheet)
                on_cards.add(c.content.worksheet)
                cards.append(CardMapping(card_id=f"{did}/{c.component_id}", component_id=c.component_id,
                                         worksheet=c.content.worksheet, worksheet_id=q.worksheet_id if q else "",
                                         query_id=q.query_id if q else None,
                                         layout_ref=f"dashboard_layout.json#/dashboards/{di}/components/{c.component_id}",
                                         worksheet_ref=f"worksheets.json#/worksheets/{ws_index[c.content.worksheet]}"))
            elif ctype in ("filter_control", "highlight_control") and c.content.filter_id:
                fid = c.content.filter_id
                params = sorted(p.name for p in reg.params.values() if p.owner == fid)
                affects = [q.query_id for q in queries if any(f.filter_id == fid for f in q.filters)]
                controls.append(ControlMapping(component_id=c.component_id, component_type=ctype, filter_id=fid,
                                               runtime_parameters=params, affects_query_ids=affects))
            elif ctype == "parameter_control" and c.content.parameter_id:
                pid = c.content.parameter_id
                params = sorted(p.name for p in reg.params.values() if p.owner == pid)
                affects = [q.query_id for q in queries if set(params) & set(q.runtime_parameters)]
                controls.append(ControlMapping(component_id=c.component_id, component_type=ctype, parameter_id=pid,
                                               runtime_parameters=params, affects_query_ids=affects))
        actions = []
        for a in wb.actions:
            if a.source_dashboard not in (None, d.name):
                continue
            actions.append(ActionMapping(
                action=a.name, caption=a.caption, source_worksheet=a.source_worksheet,
                source_card_ids=[cm.card_id for cm in cards if cm.worksheet == a.source_worksheet],
                runtime_parameters=sorted(p.name for p in reg.params.values() if p.owner == a.name),
                target_query_ids=[q.query_id for q in queries if any(f.filter_id == a.name for f in q.filters)],
                auto_clear=a.auto_clear))
        dashboards.append(DashboardMapping(dashboard=d.name, dashboard_id=did, cards=cards, controls=controls,
                                           actions=actions))
    return QueryMapping(source=wb.source, dashboards=dashboards,
                        worksheets_without_cards=[w.name for w in wb.worksheets if w.name not in on_cards])


class _ZoneView:
    """Adapter so Phase 1 zones look like Phase 2 components for mapping."""

    def __init__(self, z):
        from types import SimpleNamespace
        t = {"visualization": "visualization", "filter_control": "filter_control",
             "parameter_control": "parameter_control"}.get(z.role, z.role)
        self.component_id, self.component_type = z.zone_id, t
        self.content = SimpleNamespace(worksheet=z.worksheet, filter_id=z.linked_filter_id,
                                       parameter_id=z.linked_parameter_id)


# --------------------------------------------------------------------------
def write_query_outputs(qdoc, sdoc, mapping, diags, out_dir: Path) -> dict[str, str]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, model in zip(OUTPUT_FILES, (qdoc, mapping, sdoc, diags)):
        text = json.dumps(model.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        hashes[name] = hashlib.sha256(text.encode()).hexdigest()
    report = render_report(qdoc, sdoc, mapping, diags)
    (out / "query_report.md").write_text(report, encoding="utf-8", newline="\n")
    hashes["query_report.md"] = hashlib.sha256(report.encode()).hexdigest()
    manifest = {"schema_version": qdoc.schema_version, "generator": GENERATOR,
                "source": qdoc.source.model_dump(mode="json"), "files": hashes}
    (out / "query_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8", newline="\n")
    return hashes


def render_report(qdoc, sdoc, mapping, diags) -> str:
    yes = lambda b: "yes" if b else "no"  # noqa: E731
    sql_by_id = {s.sql_id: s for s in sdoc.queries}
    lines = ["# Phase 3 query report", "", f"Workbook: `{qdoc.source.file}`  (sha256 `{qdoc.source.sha256[:12]}…`)", "",
             "## Confidence levels per worksheet", "",
             "| Worksheet | Query id | Status | Metadata | SQL generated | Syntax | Schema-bound | Executed | Matches Tableau |",
             "|---|---|---|---|---|---|---|---|---|"]
    for q in qdoc.queries:
        v = q.validation
        lines.append(f"| {q.worksheet_name} | `{q.query_id}` | **{v.status}** | {yes(v.metadata_extracted)} | "
                     f"{yes(v.sql_generated)} | {yes(v.sql_syntax_validated)} | {yes(v.sql_schema_bound)} | "
                     f"{yes(v.sql_execution_validated)}{' (' + v.execution_data + ')' if v.execution_data else ''} | "
                     f"{yes(v.results_validated_against_tableau)} |")
    lines += ["", "## Blockers and unsupported semantics", ""]
    for q in qdoc.queries:
        lines.append(f"**{q.worksheet_name}**")
        for b in q.validation.blockers:
            lines.append(f"- {b}")
        lines.append("")
    lines += ["## Diagnostics", "", "| Severity | Code | Subject | Message |", "|---|---|---|---|"]
    order = {"blocker": 0, "error": 1, "warning": 2, "info": 3}
    for d in sorted(diags.diagnostics, key=lambda d: (order[d.severity], d.code, d.subject)):
        msg = d.message.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {d.severity} | {d.code} | {d.subject.replace('|', '/')} | {msg[:240]} |")
    lines += ["", "## Card mapping", ""]
    for dm in mapping.dashboards:
        lines.append(f"**{dm.dashboard}**")
        for c in dm.cards:
            lines.append(f"- card `{c.card_id}` → worksheet `{c.worksheet}` → `{c.query_id}`")
        for c in dm.controls:
            lines.append(f"- control #{c.component_id} ({c.component_type}) binds {c.runtime_parameters} → "
                         f"{len(c.affects_query_ids)} queries")
        for a in dm.actions:
            lines.append(f"- action {a.caption} from `{a.source_worksheet}` binds {a.runtime_parameters} → "
                         f"{len(a.target_query_ids)} queries")
        lines.append("")
    lines += ["## SQL (parameterized)", ""]
    for q in qdoc.queries:
        s = sql_by_id.get(q.sql_id) if q.sql_id else None
        lines += [f"### {q.worksheet_name}", ""]
        lines += (["```sql", s.sql, "```", ""] if s and s.sql else ["_No SQL generated: " + "; ".join(q.unsupported) + "_", ""])
    return "\n".join(lines) + "\n"
