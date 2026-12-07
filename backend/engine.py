"""Query execution service.

execute(query_id, parameters):
 1. resolve the query in the Phase 3 registry (query_objects.json / sql_queries.json);
 2. refuse unsupported queries (no SQL was generated for them);
 3. verify the SQL text still matches its recorded sha256 and is a single SELECT;
 4. reject unknown parameter names, then validate types / allowed values / nullability
    with the Phase 3 binder (``compiler.bindings``) - invalid input is never reset to a default;
 5. make sure every source table is loaded and schema-valid (else missing_data_source /
    schema_mismatch, listing the required sources);
 6. run the parameterized SQL on a read-only DuckDB cursor with bound values;
 7. return columns + types + rows (limited) + effective parameters + provenance.

Only SQL from sql_queries.json is ever executed; display_sql_with_defaults is never used.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Optional

import duckdb
import sqlglot
from sqlglot import exp

from compiler.bindings import BindingError, bind

from .catalog import Catalog, WorkbookBundle
from .config import Settings
from .datasource import DataSourceManager
from .errors import (
    ConfigurationError, InvalidParameter, InvalidRequest, MissingDataSource, QueryExecutionFailed, SchemaMismatch,
    UnknownParameter, UnsupportedQuery,
)
from .serialization import json_kind, to_json

_PATHISH = re.compile(r"""(?:[A-Za-z]:)?[\\/][^\s"'`]+""")


def _safe(msg: str) -> str:
    """First line of a database error with anything path-like removed."""
    return _PATHISH.sub("<path>", (msg or "").splitlines()[0])[:300]


class QueryEngine:
    def __init__(self, settings: Settings, catalog: Catalog, sources: DataSourceManager):
        self.settings, self.catalog, self.sources = settings, catalog, sources

    # ------------------------------------------------------------------
    def readiness(self, query_id: str) -> dict:
        b, q, s = self.catalog.query(query_id)
        if s.sql is None:
            return {"ready": False, "reason": "unsupported", "tables": []}
        return self.sources.readiness(b, q)

    def metadata(self, query_id: str) -> dict:
        b, q, s = self.catalog.query(query_id)
        diags = [d for d in b.diagnostics.diagnostics
                 if d.query_id == query_id or (d.query_id is None and _relevant(d.subject, q))]
        return {
            "query_id": q.query_id, "workbook_id": b.id,
            "worksheet": {"id": q.worksheet_id, "name": q.worksheet_name},
            "datasource": {"id": q.datasource_id, "caption": q.datasource_caption,
                           "tables": [{"table": t.tableau_name, "sql_name": t.sql_name, "relation_type": t.relation_type,
                                       "columns": [c.model_dump() for c in t.columns]} for t in q.source_tables],
                           "tableau_extract_snapshot": b.extract_snapshot(q.datasource_id)},
            "dimensions": [d.model_dump() for d in q.dimensions],
            "measures": [m.model_dump() for m in q.measures],
            "calculated_expressions": [c.model_dump(exclude={"source"}) for c in q.calculated_expressions],
            "filters": [f.model_dump(exclude={"source"}) for f in q.filters],
            "sort": [x.model_dump(exclude={"source"}) for x in q.sort],
            "measure_names": [m.model_dump() for m in q.measure_names],
            "client_side": [c.model_dump() for c in q.client_side],
            "output_schema": [c.model_dump() for c in q.output_schema],
            "parameters": [p.model_dump(mode="json") for p in s.parameters],
            "sql": s.sql, "sql_sha256": s.sql_sha256, "dialect": s.dialect,
            "validation": q.validation.model_dump(mode="json"),
            "supported": s.sql is not None,
            "unsupported": q.unsupported,
            "readiness": self.readiness(query_id),
            "card_ids": self.catalog.cards_for_query(query_id),
            "diagnostics": [d.model_dump(mode="json", exclude={"source"}) for d in diags],
            "example_request": {"parameters": {p.name: p.default for p in s.parameters if p.kind == "tableau_parameter"}},
        }

    # ------------------------------------------------------------------
    def check_parameters(self, b: WorkbookBundle, names: list[str], values: dict[str, Any],
                         scope: str = "this request") -> dict[str, Any]:
        """Validate values against the given placeholder specs (unknown names rejected)."""
        if not isinstance(values, dict):
            raise InvalidRequest("'parameters' must be an object of name -> value")
        unknown = sorted(set(values) - set(names))
        if unknown:
            known_elsewhere = sorted(set(unknown) & set(b.params))
            hint = (f" {known_elsewhere} belong to this workbook but are not used by {scope}."
                    if known_elsewhere else "")
            raise UnknownParameter(f"{scope} does not accept parameter(s) {unknown}.{hint} "
                                   "See GET /api/queries/{query_id}/metadata for accepted names and example_request.",
                                   {"unknown": unknown, "accepted": sorted(names),
                                    "used_elsewhere_in_workbook": known_elsewhere})
        specs = [b.params[n] for n in names]
        try:
            return bind(specs, values)
        except BindingError as e:
            name = str(e).split(":", 1)[0]
            spec = b.params.get(name)
            raise InvalidParameter(str(e), {"parameter": name,
                                            "expected_type": spec.sql_type if spec else None,
                                            "allowed_values": spec.allowed_values if spec else None,
                                            "nullable": spec.nullable if spec else None}) from None

    def _limit(self, limit: Optional[int], offset: int) -> tuple[int, int]:
        lim = self.settings.default_limit if limit is None else limit
        if not isinstance(lim, int) or lim < 1 or lim > self.settings.max_rows:
            raise InvalidRequest(f"limit must be between 1 and {self.settings.max_rows}",
                                 {"max_rows": self.settings.max_rows})
        if not isinstance(offset, int) or offset < 0:
            raise InvalidRequest("offset must be >= 0")
        return lim, offset

    @staticmethod
    def _verify_sql(qid: str, sql: str, sha: Optional[str]) -> None:
        if hashlib.sha256(sql.encode("utf-8")).hexdigest() != sha:
            raise ConfigurationError(f"SQL for {qid} no longer matches its recorded hash; regenerate Phase 3 outputs")
        try:
            stmts = sqlglot.parse(sql, read="duckdb")
        except Exception:  # noqa: BLE001
            raise ConfigurationError(f"SQL for {qid} does not parse") from None
        if len(stmts) != 1 or not isinstance(stmts[0], exp.Select):
            raise ConfigurationError(f"SQL for {qid} is not a single SELECT statement")

    def execute(self, query_id: str, parameters: Optional[dict] = None, limit: Optional[int] = None,
                offset: int = 0, card_id: Optional[str] = None) -> dict:
        b, q, s = self.catalog.query(query_id)
        if card_id is not None:
            self.catalog.card(card_id)
            if card_id not in self.catalog.cards_for_query(query_id):
                raise InvalidRequest(f"card {card_id!r} does not display query {query_id!r}")
        if s.sql is None or q.validation.status == "unsupported":
            raise UnsupportedQuery(f"query {query_id} has no SQL: its Tableau semantics are not reproduced",
                                   {"reasons": q.unsupported, "worksheet": q.worksheet_name})
        self._verify_sql(query_id, s.sql, s.sql_sha256)
        supplied = dict(parameters or {})
        bound = self.check_parameters(b, list(q.runtime_parameters), supplied,
                                      f"query {query_id} (worksheet '{q.worksheet_name}')")
        lim, off = self._limit(limit, offset)

        ready = self.sources.readiness(b, q)
        if not ready["ready"]:
            self._raise_not_ready(b, q, ready)
        state = self.sources.state(b, q.datasource_id)
        cur = state.con.cursor()
        try:
            res = cur.execute(s.sql, bound)
            desc = [(d[0], str(d[1])) for d in res.description]
            if off:
                res.fetchmany(off)
            raw = res.fetchmany(lim + 1)
        except duckdb.Error as e:
            raise QueryExecutionFailed("the database rejected the query", {"error": type(e).__name__,
                                                                            "detail": _safe(str(e))}) from None
        finally:
            cur.close()

        names = [d[0] for d in desc]
        expected = [c.name for c in q.output_schema]
        if names != expected:
            raise ConfigurationError(f"result columns of {query_id} differ from its output schema",
                                     {"expected": expected, "got": names})
        problems: dict = {}
        has_more = len(raw) > lim
        rows = [[to_json(v, problems) for v in r] for r in raw[:lim]]
        out_meta = {c.name: c for c in q.output_schema}
        columns = [{"name": n, "sql_type": t, "json_type": json_kind(t), "role": out_meta[n].role,
                    "caption": out_meta[n].caption, "field_instance": out_meta[n].field_instance,
                    "hidden": out_meta[n].hidden} for n, t in desc]
        diags = [{"code": d.code, "severity": d.severity, "message": d.message}
                 for d in b.diagnostics.diagnostics if d.query_id == query_id]
        if problems.get("non_finite"):
            diags.append({"code": "NON_FINITE_VALUES", "severity": "warning",
                          "message": f"{problems['non_finite']} NaN/Infinity value(s) returned as null"})
        return {
            "query_id": query_id, "card_id": card_id, "workbook_id": b.id,
            "worksheet": {"id": q.worksheet_id, "name": q.worksheet_name},
            "status": "ok",
            "columns": columns, "rows": rows, "row_count": len(rows),
            "offset": off, "limit": lim, "has_more": has_more, "next_offset": off + len(rows) if has_more else None,
            "parameters": {"effective": to_json(bound, {}), "supplied": sorted(supplied),
                           "defaulted": sorted(set(bound) - set(supplied))},
            "filters": _filter_state(q, bound),
            "measure_names": [m.model_dump() for m in q.measure_names],
            "client_side": [c.model_dump() for c in q.client_side],
            "data_provenance": self._provenance(b, q, ready),
            "diagnostics": diags,
        }

    def _raise_not_ready(self, b: WorkbookBundle, q, ready: dict):
        bad = [t for t in ready["tables"] if t["state"] != "loaded"]
        mism = [t for t in bad if t["state"] == "schema_mismatch"]
        if mism and len(mism) == len(bad):
            st = self.sources.state(b, q.datasource_id)
            reports = [st.tables[t["sql_name"]].report.as_dict(include_examples=True) for t in mism]
            raise SchemaMismatch("supplied data does not match the workbook's declared schema",
                                 {"workbook_id": b.id, "tables": reports})
        raise MissingDataSource(
            f"execution is blocked: required data for '{q.worksheet_name}' is not available",
            {"workbook_id": b.id, "query_id": q.query_id,
             "required_sources": [{"table": t["table"], "state": t["state"],
                                   "expected_file_name": t["table"] if t["state"] in ("missing", "no_data_dir") else None}
                                  for t in ready["tables"]],
             "data_dir_configured": ready["data_dir_configured"],
             "how_to_fix": "place the files, under these exact names, in the data_dir configured for this workbook"})

    def _provenance(self, b: WorkbookBundle, q, ready: dict) -> dict:
        synthetic = b.config.data_label == "synthetic-fixture"
        snap = b.extract_snapshot(q.datasource_id)
        st = self.sources.state(b, q.datasource_id)
        return {
            "label": b.config.data_label,
            "synthetic": synthetic,
            "statement": ("SYNTHETIC test data: hand-written rows for engine testing; not data from any real "
                          "workbook." if synthetic else
                          "Computed from the CSV files supplied in the configured data folder."),
            "sources": [{"table": t.tableau_name, "rows": t.report.rows, "sha256": t.report.sha256,
                         "date_formats": {c.name: c.date_format for c in t.report.columns if c.date_format}}
                        for t in (st.tables[x["sql_name"]] for x in ready["tables"]) if t.report],
            "tableau_snapshot": {"extract_update_time": snap,
                                 "results_validated_against_snapshot": False,
                                 "note": ("Tableau rendered this workbook from an extract refreshed " + snap +
                                          "; these results have not been compared with it.") if snap else
                                         "No Tableau extract snapshot is recorded; results have not been compared "
                                         "with Tableau."},
        }

    # ------------------------------------------------------------------
    def execute_dashboard(self, dashboard_id: str, parameters: Optional[dict] = None,
                          card_ids: Optional[list[str]] = None, limit: Optional[int] = None) -> dict:
        b, dm = self.catalog.dashboard(dashboard_id)
        supplied = dict(parameters or {})
        cards = dm.cards
        if card_ids is not None:
            known = {c.card_id for c in cards}
            unknown = [c for c in card_ids if c not in known]
            if unknown:
                self.catalog.card(unknown[0], dashboard_id)
            cards = [c for c in cards if c.card_id in set(card_ids)]
        names = sorted({n for c in cards if c.query_id for n in b.query_by_id[c.query_id].runtime_parameters})
        self.check_parameters(b, names, supplied, f"dashboard {dashboard_id}")  # whole request rejected
        self._limit(limit, 0)
        results, ok, failed = [], [], []
        for c in cards:
            entry = {"card_id": c.card_id, "component_id": c.component_id, "worksheet": c.worksheet,
                     "query_id": c.query_id}
            try:
                if c.query_id is None:
                    raise UnsupportedQuery(f"card {c.card_id} has no query")
                accepted = set(b.query_by_id[c.query_id].runtime_parameters)
                mine = {k: v for k, v in supplied.items() if k in accepted}
                r = self.execute(c.query_id, mine, limit, 0, c.card_id)
                r["parameters"]["ignored"] = sorted(set(supplied) - accepted)
                entry.update(ok=True, result=r, error=None)
                ok.append(c.card_id)
            except (UnsupportedQuery, MissingDataSource, SchemaMismatch, QueryExecutionFailed, ConfigurationError) as e:
                entry.update(ok=False, result=None, error=e.body()["error"])
                failed.append(c.card_id)
            results.append(entry)
        status = "complete" if not failed else ("failed" if not ok else "partial")
        return {"dashboard_id": dashboard_id, "workbook_id": b.id, "status": status,
                "summary": {"requested": len(cards), "succeeded": len(ok), "failed": len(failed)},
                "succeeded": ok, "failed": failed, "parameters": {"supplied": sorted(supplied)}, "cards": results}


def _filter_state(q, bound: dict) -> list[dict]:
    out = []
    for f in q.filters:
        if f.status != "compiled":
            continue
        names = f.runtime_parameters
        if f.kind == "action":
            act = next((n for n in names if n.endswith("_active")), None)
            active = bool(bound.get(act)) if act else False
        else:
            flag = next((n for n in names if n.endswith("_all")), None)
            active = not bool(bound.get(flag)) if flag else True
        out.append({"filter_id": f.filter_id, "kind": f.kind, "scope": f.scope, "field": f.field_caption,
                    "active": active, "runtime_parameters": names,
                    "values": {n: to_json(bound.get(n), {}) for n in names}})
    return out


def _relevant(subject: str, q) -> bool:
    tables = {f"table:{t.tableau_name}" for t in q.source_tables}
    return subject in tables or subject == f"datasource:{q.datasource_id}" or subject == "workbook" or \
        subject.startswith("relationship:") and bool(q.joins)
