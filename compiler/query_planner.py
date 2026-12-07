"""Worksheet -> query plan.

A plan is everything needed to produce one SQL statement for one worksheet:
dimensions (GROUP BY), measures (aggregates), the FROM clause (base table,
relationship joins or physical joins), filter predicates with runtime
placeholders, and ORDER BY. It is built purely from Phase 1 metadata and is
not specific to any workbook.

Tableau semantics reproduced (and the limits, reported as diagnostics):
* level of detail = all dimensions on rows/cols/marks; measures aggregate at it;
* Count of a table object -> COUNT(*) of that table's rows;
* filters on fields of a *related* table become a semi-join through the
  relationship (no row multiplication), mirroring relationship semantics;
* dimensions from a related table become a LEFT JOIN, exact only if the
  related key is unique - flagged until the data proves it.
"""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlglot import exp

from extractor.parse_workbook import parse_field_ref, strip_quotes
from extractor.schema import FieldRef, Filter, Workbook, Worksheet

from .calc_translator import CalcTranslator, ExprContext, Typed, Unsupported
from .query_schema import (
    Aggregation, CalculatedExpression, ClientSideRequirement, Dimension, FieldDependency, FilterSpec,
    JoinSpec, Measure, MeasureNamesEntry, OutputColumn, QueryDiagnostic, RuntimeParameter, SortSpec,
    SourceColumn, SourceTable,
)
from .symbols import PARAMETERS_DS, Symbol, SymbolTable, sanitize, sql_type

MEASURE_CODES = {"avg": "AVG", "sum": "SUM", "min": "MIN", "max": "MAX", "cnt": "COUNT", "ctd": "COUNTD",
                 "med": "MEDIAN", "stdev": "STDEV", "var": "VAR", "usr": "AGG", "attr": "ATTR"}
TRUNC_CODES = {"tyr": "YEAR", "tqr": "QUARTER", "tmn": "MONTH", "tdy": "DAY", "twk": "WEEK"}
PART_CODES = {"yr": "YEAR", "qr": "QUARTER", "mn": "MONTH", "dy": "DAY"}
CUSTOM_SQL_DIALECTS = {"postgres": "postgres", "sqlserver": "tsql", "mysql": "mysql", "snowflake": "snowflake",
                       "bigquery": "bigquery", "oracle": "oracle", "redshift": "redshift", "teradata": "teradata",
                       "hive": "hive", "databricks": "databricks", "presto": "presto", "duckdb": "duckdb",
                       "sqlite": "sqlite"}


def _cast(e: exp.Expression, t: str) -> exp.Expression:
    return exp.Cast(this=e, to=exp.DataType.build(t, dialect="duckdb"))


def _table(name: str) -> exp.Table:
    return exp.Table(this=exp.to_identifier(name, quoted=True))


def _ph(name: str, t: str) -> exp.Expression:
    return _cast(exp.Placeholder(this=name), t)


# --------------------------------------------------------------------------
class ParamRegistry:
    """One RuntimeParameter spec per placeholder name, shared by every query."""

    def __init__(self):
        self.params: dict[str, RuntimeParameter] = {}

    def add(self, p: RuntimeParameter) -> str:
        name, i = p.name, 2
        while name in self.params and (self.params[name].owner, self.params[name].kind) != (p.owner, p.kind):
            name, i = f"{p.name}_{i}", i + 1
        if name not in self.params:
            self.params[name] = p.model_copy(update={"name": name})
        return name


@dataclass
class Plan:
    worksheet: Worksheet
    datasource: str
    dims: list[tuple[Dimension, exp.Expression]] = field(default_factory=list)
    measures: list[tuple[Measure, exp.Expression]] = field(default_factory=list)
    from_: Optional[exp.Expression] = None
    joins: list[tuple[JoinSpec, Optional[exp.Join]]] = field(default_factory=list)
    ctes: list[tuple[str, exp.Expression]] = field(default_factory=list)
    filters: list[tuple[FilterSpec, Optional[exp.Expression]]] = field(default_factory=list)
    sort: list[SortSpec] = field(default_factory=list)
    source_tables: list[SourceTable] = field(default_factory=list)
    base_table: Optional[str] = None
    calcs: list[CalculatedExpression] = field(default_factory=list)
    field_deps: dict[str, FieldDependency] = field(default_factory=dict)
    measure_names: list[MeasureNamesEntry] = field(default_factory=list)
    client_side: list[ClientSideRequirement] = field(default_factory=list)
    params_used: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    diags: list[QueryDiagnostic] = field(default_factory=list)
    count_tables: set = field(default_factory=set)  # object ids counted with COUNT(*)


class WorksheetPlanner:
    def __init__(self, wb: Workbook, symbols: SymbolTable, registry: ParamRegistry):
        self.wb, self.st, self.reg = wb, symbols, registry

    # ------------------------------------------------------------------
    def plan(self, ws: Worksheet, query_id: str) -> Plan:
        dss = [d for d in ws.datasources if d != PARAMETERS_DS]
        plan = Plan(worksheet=ws, datasource=dss[0] if dss else "")
        self.query_id = query_id
        if len(dss) != 1:
            self._unsupported(plan, "MULTIPLE_DATASOURCES", f"worksheet uses {len(dss)} datasources {dss}; "
                              "data blending is not reproduced")
            return plan
        self.ds = plan.datasource
        self.dsm = self.st.datasources[self.ds]
        self.tr = CalcTranslator(ExprContext(self.st, self.ds, self._column, self._parameter))
        self.plan_ = plan
        if ws.aggregated is False:
            self._unsupported(plan, "DISAGGREGATED_VIEW", "'Aggregate Measures' is off; row-level views are not "
                              "reproduced")
            return plan
        try:
            self._fields(plan)
            self._from(plan)
            self._filters(plan)
            self._sorts(plan)
        except Unsupported as e:
            self._unsupported(plan, "UNSUPPORTED_SEMANTICS", str(e))
        return plan

    # ---- context callbacks ---------------------------------------------------
    def _column(self, sym: Symbol) -> exp.Expression:
        t = self.st.table(self.ds, sym.table_object_id or "")
        if t is None:
            raise Unsupported(f"physical field {sym.key} has no table")
        self._dep(sym)
        return exp.column(sym.column, table=t.sql_name, quoted=True)

    def _parameter(self, sym: Symbol) -> tuple[exp.Expression, str]:
        p = sym.parameter
        t = sql_type(p.datatype) or "VARCHAR"
        allowed = [m.value for m in p.members] if p.domain_type == "list" else None
        default: Any = p.current_value
        if default is not None and t in ("BIGINT", "DOUBLE"):
            default = float(default) if t == "DOUBLE" else int(float(default))
        name = self.reg.add(RuntimeParameter(
            name=self.st.parameter_placeholder(p), kind="tableau_parameter", sql_type=t, default=default,
            allowed_values=allowed, owner=p.parameter_id,
            description=f"Tableau parameter '{p.caption or p.name}' ({p.domain_type})"))
        self._use_param(name)
        self._dep(sym)
        return _ph(name, t), name

    def _use_param(self, name):
        if name not in self.plan_.params_used:
            self.plan_.params_used.append(name)

    def _dep(self, sym: Symbol, via: Optional[str] = None):
        d = self.plan_.field_deps.get(sym.key)
        if d is None:
            t = self.st.table(self.ds, sym.table_object_id or "") if sym.table_object_id else None
            d = FieldDependency(key=sym.key, caption=sym.caption, kind=sym.kind if sym.kind != "unknown" else "physical",
                                table_object_id=sym.table_object_id, column=sym.column, datatype=sym.datatype)
            self.plan_.field_deps[sym.key] = d
            _ = t
        if via and via not in d.via:
            d.via.append(via)

    def _unsupported(self, plan: Plan, code: str, msg: str, source=None):
        plan.unsupported.append(msg)
        plan.diags.append(QueryDiagnostic(code=code, severity="error", subject=f"worksheet:{plan.worksheet.name}",
                                          message=msg, query_id=self.query_id, source=source or plan.worksheet.source))

    def _diag(self, code, severity, msg, source=None, **details):
        self.plan_.diags.append(QueryDiagnostic(code=code, severity=severity,
                                                subject=f"worksheet:{self.plan_.worksheet.name}", message=msg,
                                                query_id=self.query_id, details=details, source=source))

    # ---- symbols and expressions ---------------------------------------
    def _symbol(self, ref: FieldRef) -> Symbol:
        ds = ref.datasource or self.ds
        if ds != self.ds and ds != PARAMETERS_DS:
            raise Unsupported(f"field {ref.raw} comes from another datasource")
        name = ref.field if ref.derivation_code else ref.instance
        sym = self.st.resolve(ds, name)
        if sym is None:
            raise Unsupported(f"field {ref.raw} is not defined in datasource {ds}")
        return sym

    def _calc_record(self, sym: Symbol):
        if sym.kind not in ("calculation", "group") or any(c.field == sym.key for c in self.plan_.calcs):
            return
        t = self.tr.translate(sym)
        calc = sym.calculation
        self.plan_.calcs.append(CalculatedExpression(
            field=sym.key, caption=sym.caption, calc_class=calc.calc_class if calc else None,
            formula=calc.formula if calc else None, translator=t.translator,
            status="translated" if t.status == "translated" else "unsupported",
            sql=t.expr.sql(dialect="duckdb") if t.expr is not None else None, is_aggregate=t.is_aggregate,
            parameters=t.parameters, references=t.references, notes=t.notes, reason=t.reason,
            source=calc.source if calc else None))
        for r in t.references:
            s = self.st.symbols.get(r)
            if s is not None:
                self._dep(s, via=sym.key)
                self._calc_record(s)
        if t.status != "translated":
            raise Unsupported(f"calculation '{sym.caption}' cannot be translated: {t.reason}")

    def dimension_expr(self, ref: FieldRef) -> Typed:
        sym = self._symbol(ref)
        self._dep(sym)
        self._calc_record(sym)
        base = self.tr.field(sym)
        if base.is_aggregate:
            raise Unsupported(f"aggregate calculation {sym.caption} used as a dimension")
        code = ref.derivation_code
        if code in (None, "none"):
            return base
        if code in TRUNC_CODES:
            unit = TRUNC_CODES[code]
            if unit == "WEEK" and (self.dsm.start_of_week or "").lower() != "monday":
                raise Unsupported(f"week truncation with start-of-week {self.dsm.start_of_week!r}; DuckDB weeks "
                                  "start on Monday")
            if base.datatype not in ("date", "datetime"):
                raise Unsupported(f"date truncation of non-date field {sym.caption}")
            e = exp.DateTrunc(this=base.expr, unit=exp.Literal.string(unit))
            # DuckDB DATE_TRUNC returns TIMESTAMP; Tableau keeps a date field a date
            return Typed(_cast(e, "DATE") if base.datatype == "date" else e, False, base.datatype)
        if code in PART_CODES:
            if base.datatype not in ("date", "datetime"):
                raise Unsupported(f"date part of non-date field {sym.caption}")
            return Typed(exp.Extract(this=exp.var(PART_CODES[code]), expression=base.expr), False, "integer")
        raise Unsupported(f"derivation {ref.derivation or code!r} on {sym.caption} is not supported")

    def measure_expr(self, ref: FieldRef) -> tuple[Typed, str]:
        sym = self._symbol(ref)
        self._dep(sym)
        code = ref.derivation_code
        if sym.kind == "table_count":
            if code != "cnt":
                raise Unsupported(f"{ref.derivation} of a table object is not supported")
            info = self.st.table(self.ds, sym.table_object_id)
            if info is None:
                raise Unsupported(f"table object {sym.name} not found")
            self.plan_.count_tables.add(sym.table_object_id)
            return Typed(exp.Count(this=exp.Star()), True, "integer"), "COUNT_ROWS"
        self._calc_record(sym)
        base = self.tr.field(sym)
        agg = MEASURE_CODES.get(code or "")
        if agg is None:
            raise Unsupported(f"field {ref.raw} has no aggregation")
        if agg == "AGG":
            if not base.is_aggregate:
                raise Unsupported(f"{sym.caption} is marked as an aggregate calculation but is row-level")
            return base, "AGG"
        if base.is_aggregate:
            raise Unsupported(f"{agg} over aggregate calculation {sym.caption}")
        if agg == "ATTR":
            raise Unsupported("ATTR() aggregation (returns '*' for multiple values) is not reproduced")
        fn = {"AVG": exp.Avg, "SUM": exp.Sum, "MIN": exp.Min, "MAX": exp.Max, "MEDIAN": exp.Median,
              "STDEV": exp.Stddev, "VAR": exp.Variance}
        if agg == "COUNT":
            return Typed(exp.Count(this=base.expr), True, "integer"), agg
        if agg == "COUNTD":
            return Typed(exp.Count(this=exp.Distinct(expressions=[base.expr])), True, "integer"), agg
        return Typed(fn[agg](this=base.expr), True, "real" if agg in ("AVG", "MEDIAN", "STDEV", "VAR")
                     else base.datatype), agg

    # ---- shelves -> dimensions / measures -------------------------------------
    def _caption(self, ref: FieldRef, agg: Optional[str] = None) -> str:
        try:
            sym = self._symbol(ref)
            cap = sym.caption
            if sym.kind == "table_count":
                info = self.st.table(self.ds, sym.table_object_id)
                cap = info.table.name if info else cap
        except Unsupported:
            cap = ref.instance
        code = ref.derivation_code
        if agg:
            return f"{'CNT' if agg == 'COUNT_ROWS' else agg}({cap})"
        if code in TRUNC_CODES:
            return f"{TRUNC_CODES[code]}({cap})"
        if code in PART_CODES:
            return f"{PART_CODES[code]}-PART({cap})"
        return cap

    def _out_name(self, ref: FieldRef, taken: set) -> str:
        sym = None
        try:
            sym = self._symbol(ref)
        except Unsupported:
            pass
        field_part = sym.name if sym else ref.field
        base = sanitize(f"{ref.derivation_code}_{field_part}" if ref.derivation_code else field_part)
        name, i = base, 2
        while name in taken:
            name, i = f"{base}_{i}", i + 1
        taken.add(name)
        return name

    def _fields(self, plan: Plan):
        ws = plan.worksheet
        refs: list[tuple[FieldRef, str]] = [(f, "rows") for f in ws.rows.fields] + [(f, "cols") for f in ws.cols.fields]
        for i, p in enumerate(ws.panes):
            for e in p.encodings:
                if e.field:
                    refs.append((e.field, f"pane{p.pane_id or i}:{e.channel}"))
        taken: set = set()
        seen_dim: dict[str, Dimension] = {}
        seen_mea: dict[str, Measure] = {}
        uses_measure_names = uses_measure_values = False
        generated = []
        for ref, where in refs:
            if ref.special == "measure_names":
                uses_measure_names = True
                continue
            if ref.special == "measure_values":
                uses_measure_values = True
                continue
            if ref.special == "generated_geo":
                generated.append(ref.instance)
                continue
            if ref.datasource == PARAMETERS_DS:
                continue  # a parameter on a shelf/mark is a constant, not data
            key = ref.raw
            is_measure = ref.derivation_code in MEASURE_CODES
            if is_measure:
                if key in seen_mea:
                    seen_mea[key].used_in.append(where)
                    continue
                t, agg = self.measure_expr(ref)
                m = Measure(output_name=self._out_name(ref, taken), caption=self._caption(ref, agg),
                            field_instance=ref.raw, base_field=self._symbol(ref).key, aggregation=agg,
                            sql=t.expr.sql(dialect="duckdb"), used_in=[where])
                seen_mea[key] = m
                plan.measures.append((m, t.expr))
            else:
                if key in seen_dim:
                    seen_dim[key].used_in.append(where)
                    continue
                t = self.dimension_expr(ref)
                d = Dimension(output_name=self._out_name(ref, taken), caption=self._caption(ref),
                              field_instance=ref.raw, base_field=self._symbol(ref).key,
                              derivation=ref.derivation, role_type=ref.role_type,
                              sql=t.expr.sql(dialect="duckdb"), used_in=[where])
                seen_dim[key] = d
                plan.dims.append((d, t.expr))

        if uses_measure_names or uses_measure_values:
            mn = next((f for f in ws.filters if f.kind == "measure_names"), None)
            if mn is None or not mn.members:
                raise Unsupported("Measure Names/Values without a Measure Names filter: the measure list is not "
                                  "stored explicitly")
            order = next((s.order for s in ws.sorts if s.kind == "manual-sort" and s.field
                          and s.field.special == "measure_names"), None)
            members = [strip_quotes(m) for m in mn.members]
            if order:
                rank = {strip_quotes(o): i for i, o in enumerate(order)}
                members.sort(key=lambda m: rank.get(m, len(rank)))
            for i, member in enumerate(members):
                ref = parse_field_ref(member)
                if ref.raw in seen_mea:
                    m = seen_mea[ref.raw]
                else:
                    t, agg = self.measure_expr(ref)
                    m = Measure(output_name=self._out_name(ref, taken), caption=self._caption(ref, agg),
                                field_instance=ref.raw, base_field=self._symbol(ref).key, aggregation=agg,
                                sql=t.expr.sql(dialect="duckdb"), used_in=["measure_values"])
                    seen_mea[ref.raw] = m
                    plan.measures.append((m, t.expr))
                plan.measure_names.append(MeasureNamesEntry(output_name=m.output_name, measure_names_member=member,
                                                            caption=m.caption, order=i))
            self._diag("MEASURE_NAMES_PIVOT", "info", f"Measure Names/Values: {len(members)} measures are returned "
                       "as columns of one row per mark; measure_names gives their display order.", mn.source)

        if generated:
            geo_dims = [d for d, _ in plan.dims
                        if (s := self.st.symbols.get(d.base_field)) is not None and s.semantic_role]
            if not geo_dims:
                raise Unsupported(f"generated geography {generated} without a geographic dimension")
            for d in geo_dims:
                s = self.st.symbols[d.base_field]
                plan.client_side.append(ClientSideRequirement(
                    kind="geocode", output_column=d.output_name, semantic_role=s.semantic_role,
                    generated_fields=sorted(set(generated)),
                    note="Tableau geocodes this field itself; latitude/longitude/geometry are not data. The "
                         "renderer must match values to a GeoJSON source and report unmatched names."))
            self._diag("GENERATED_GEOGRAPHY_CLIENT_SIDE", "warning",
                       f"{sorted(set(generated))} are Tableau-generated; the query returns {[d.output_name for d in geo_dims]} "
                       "and geometry must be joined client-side.", ws.source)
        if not plan.dims and not plan.measures:
            raise Unsupported("worksheet has no data fields")

    # ---- FROM: base table, relationships, physical joins ---------------------------
    def _tables_in(self, e: exp.Expression) -> set[str]:
        names = {c.table for c in e.find_all(exp.Column) if c.table}
        return {oid for oid, info in self.st.tables[self.ds].items() if info.sql_name in names}

    def _source_table(self, oid: str) -> SourceTable:
        info = self.st.table(self.ds, oid)
        t = info.table
        conn = next((c for c in self.dsm.connections if c.name == t.connection), None)
        cols = []
        for c in t.columns:
            sym = self.st.resolve(self.ds, c.name)
            cols.append(SourceColumn(name=c.name, tableau_datatype=c.datatype, sql_type=sql_type(c.datatype),
                                     collation=sym.collation if sym else {}))
        return SourceTable(object_id=oid, tableau_name=t.name, sql_name=info.sql_name, relation_type=t.relation_type,
                           custom_sql=t.custom_sql, custom_sql_dialect=conn.connection_class if t.custom_sql else None,
                           declared_location=t.declared_location, data_availability=t.data_availability,
                           text_format=t.text_format, columns=cols, source=t.source)

    def _relationship(self, a: str, b: str):
        """Direct relationship between objects a and b -> (key_a expr, key_b expr, Relationship)."""
        for r in self.dsm.relationships:
            ends = {r.left_object_id: r.left_field, r.right_object_id: r.right_field}
            if {a, b} == set(ends) and r.operator == "=":
                ka = self.st.resolve_formula_ref(self.ds, ends[a] or "")
                kb = self.st.resolve_formula_ref(self.ds, ends[b] or "")
                if ka is None or kb is None or ka.kind != "physical" or kb.kind != "physical":
                    raise Unsupported(f"relationship keys {ends} are not plain physical columns")
                return self._column(ka), self._column(kb), r
        return None

    def _rel_join_spec(self, kind, base_oid, other_oid, ka, kb, rel) -> JoinSpec:
        bi, oi = self.st.table(self.ds, base_oid), self.st.table(self.ds, other_oid)
        on = exp.EQ(this=ka, expression=kb)
        jid = f"rel:{bi.sql_name}->{oi.sql_name}:{'semi' if kind == 'relationship_semi_join' else 'left'}"
        notes = ["Tableau logical relationship: equality on the declared keys, compared exactly."]
        if not rel.left_endpoint.keys() - {"object-id"} and not rel.right_endpoint.keys() - {"object-id"}:
            notes.append("No cardinality / referential-integrity options are declared on the relationship; Tableau "
                         "applies its defaults, so key uniqueness must be checked against the data.")
        if kind == "relationship_left_join":
            notes.append("LEFT JOIN keeps unmatched base rows (Tableau keeps unmatched measure values). Exact only "
                         "if the related key is unique; otherwise base measures would be repeated.")
        else:
            notes.append("Semi-join (IN subquery): filters base rows by the related table without multiplying them.")
        return JoinSpec(join_id=jid, kind=kind, left_table=bi.sql_name, right_table=oi.sql_name,
                        on_sql=on.sql(dialect="duckdb"), applied="always",
                        declared_cardinality={"left": dict(rel.left_endpoint), "right": dict(rel.right_endpoint)},
                        notes=notes, source=rel.source)

    def _from(self, plan: Plan):
        if self.dsm.unions:
            raise Unsupported("union relations are not reproduced")
        if self.dsm.physical_joins:
            return self._physical_from(plan)
        mt: set[str] = set(plan.count_tables)
        for _, e in plan.measures:
            mt |= self._tables_in(e)
        dt: set[str] = set()
        for _, e in plan.dims:
            dt |= self._tables_in(e)
        all_t = mt | dt
        objs = list(self.st.tables[self.ds])
        if len(mt) > 1:
            raise Unsupported(f"measures come from several related tables {sorted(mt)}; Tableau aggregates each "
                              "table at its own level before combining - not reproduced")
        if mt:
            base = next(iter(mt))
        elif len(dt) == 1:
            base = next(iter(dt))
        elif not all_t and len(objs) == 1:
            base = objs[0]
        else:
            raise Unsupported(f"cannot choose a base table among {sorted(all_t) or objs}")
        plan.base_table = self.st.table(self.ds, base).sql_name
        plan.from_ = _table(plan.base_table)
        self._base_oid = base
        used = {base}
        for oid in sorted(all_t - {base}):
            rel = self._relationship(base, oid)
            if rel is None:
                raise Unsupported(f"no direct relationship between {base} and {oid}")
            ka, kb, r = rel
            spec = self._rel_join_spec("relationship_left_join", base, oid, ka, kb, r)
            join = exp.Join(this=_table(self.st.table(self.ds, oid).sql_name),
                            on=exp.EQ(this=ka, expression=kb), side="LEFT")
            plan.joins.append((spec, join))
            used.add(oid)
            self._diag("RELATIONSHIP_JOIN_UNVERIFIED", "warning",
                       f"LEFT JOIN {spec.right_table} through relationship {r.left_field}={r.right_field}: exact "
                       "only if the related key is unique, which needs the data.", r.source, join_id=spec.join_id)
        self._used_tables = used
        self._custom_sql(plan, used)

    def _physical_from(self, plan: Plan):
        joins = self.dsm.physical_joins
        top = min(joins, key=lambda j: j.source.xpath.count("/"))
        by_label = {f"join@{j.source.xpath}": j for j in joins}

        def build(label: str) -> tuple[exp.Expression, list]:
            if label in by_label:
                j = by_label[label]
                left, lj = build(j.left)
                right, rj = build(j.right)
                if j.join_type not in ("inner", "left", "right", "full"):
                    raise Unsupported(f"physical join type {j.join_type!r}")
                on = self._join_expr(j.expression)
                lj.append((j, exp.Join(this=right, on=on, side=None if j.join_type == "inner" else j.join_type.upper(),
                                       kind="INNER" if j.join_type == "inner" else None)))
                return left, lj + rj
            info = self.st.table_by_name(self.ds, label)
            if info is None:
                raise Unsupported(f"physical join operand {label!r} not resolved")
            return _table(info.sql_name), []

        base, js = build(f"join@{top.source.xpath}")
        plan.from_ = base
        plan.base_table = base.name
        for j, jexp in js:
            plan.joins.append((JoinSpec(join_id=f"phys:{j.source.xpath}", kind="physical_join",
                                        left_table=plan.base_table, right_table=jexp.this.name,
                                        on_sql=jexp.args["on"].sql(dialect="duckdb"), tableau_join_type=j.join_type,
                                        validated=False, notes=["Classic physical join: Tableau evaluates every query "
                                                                "over the joined rows, so the join is reproduced as is."],
                                        source=j.source), jexp))
        used = {oid for oid, i in self.st.tables[self.ds].items() if i.table.name in top.tables}
        self._base_oid = None
        self._used_tables = used
        self._custom_sql(plan, used)

    def _join_expr(self, tree) -> exp.Expression:
        if tree is None:
            raise Unsupported("physical join without a clause")
        op, args = tree["op"], tree["args"]
        if op in ("AND", "and") and args:
            parts = [self._join_expr(a) for a in args]
            out = parts[0]
            for p in parts[1:]:
                out = exp.And(this=out, expression=p)
            return out
        if op == "=" and len(args) == 2:
            cols = []
            for a in args:
                parts = re.findall(r"\[((?:[^\]]|\]\])*)\]", a["op"] or "")
                if len(parts) != 2:
                    raise Unsupported(f"join operand {a['op']!r} is not [table].[column]")
                info = self.st.table_by_name(self.ds, parts[0])
                if info is None:
                    raise Unsupported(f"join table {parts[0]!r} not found")
                cols.append(exp.column(parts[1], table=info.sql_name, quoted=True))
            return exp.EQ(this=cols[0], expression=cols[1])
        raise Unsupported(f"join clause operator {op!r} not supported")

    def _custom_sql(self, plan: Plan, used: set[str]):
        for oid in sorted(used):
            st = self._source_table(oid)
            plan.source_tables.append(st)
            if st.relation_type != "text":
                continue
            if "<[Parameters]" in (st.custom_sql or "") or "<Parameters." in (st.custom_sql or ""):
                raise Unsupported(f"custom SQL '{st.tableau_name}' references Tableau parameters")
            dialect = CUSTOM_SQL_DIALECTS.get(st.custom_sql_dialect or "")
            import sqlglot
            try:
                parsed = sqlglot.parse_one(st.custom_sql, read=dialect)
            except Exception as e:  # noqa: BLE001
                raise Unsupported(f"custom SQL '{st.tableau_name}' could not be parsed as {dialect or 'generic'} "
                                  f"SQL: {str(e).splitlines()[0]}")
            # Transpile, then re-parse in DuckDB: if the second rendering differs, DuckDB reads the
            # transpiled text differently (e.g. Postgres NUMERIC -> DECIMAL -> DECIMAL(18,3)).
            first = parsed.sql(dialect="duckdb")
            stable = sqlglot.parse_one(first, read="duckdb")
            second = stable.sql(dialect="duckdb")
            if first != second:
                self._diag("CUSTOM_SQL_TRANSPILE_CHANGED", "warning",
                           f"Transpiling custom SQL '{st.tableau_name}' from {dialect} changes its meaning in DuckDB "
                           "(typically a type's precision/scale). The CTE uses DuckDB's reading; verify against the "
                           "original database.", st.source, transpiled=first, duckdb_reading=second)
            plan.ctes.append((st.sql_name, stable))
            self._diag("CUSTOM_SQL_PRESERVED", "warning",
                       f"Custom SQL '{st.tableau_name}' is preserved verbatim and embedded as CTE {st.sql_name}, "
                       f"transpiled from {dialect or 'generic'} to duckdb. The tables it reads are outside the TWB "
                       "metadata, so it can only be validated against the real database.", st.source,
                       original_dialect=st.custom_sql_dialect)

    # ---- filters -------------------------------------------------------
    def _filters(self, plan: Plan):
        ws = plan.worksheet
        shared = [f for f in self.wb.shared_filters if f.scope == "datasource" and f.owner == self.ds]
        covered = set()
        for f in shared:
            self._filter(plan, f, "datasource")
            covered.add(f.field.instance)
        for f in ws.filters:
            if f.kind == "measure_names":
                plan.filters.append((FilterSpec(filter_id=f.filter_id, kind="measure_names", scope="worksheet",
                                                field_instance=f.field.raw, status="static",
                                                reason="defines which measures the worksheet shows (see measure_names)",
                                                source=f.source), None))
                continue
            self._filter(plan, f, "action" if f.kind == "action" else "worksheet")
            covered.add(f.field.instance)
        missing = [s.instance for s in ws.slices if s.instance not in covered and s.special != "measure_names"]
        if missing:
            self._diag("SLICE_WITHOUT_FILTER", "warning",
                       f"Filter-shelf fields {missing} have no filter definition; nothing is applied for them.",
                       ws.source)

    def _filter_expr(self, ref: FieldRef) -> tuple[exp.Expression, str, Optional[str]]:
        """Expression the filter tests, its SQL type, and the object id of its table."""
        t = self.dimension_expr(ref)
        tables = self._tables_in(t.expr)
        if len(tables) > 1:
            raise Unsupported(f"filter field {ref.raw} spans several tables")
        st = sql_type(t.datatype) or "VARCHAR"
        return t.expr, st, next(iter(tables), None)

    def _wrap_related(self, plan: Plan, oid: Optional[str], inner_pred: exp.Expression, fid: str
                      ) -> tuple[exp.Expression, Optional[str]]:
        """Predicate on a related table -> semi-join from the base table."""
        if oid is None or oid == self._base_oid or oid in self._used_tables:
            return inner_pred, None  # the field's table is already in FROM
        if self._base_oid is None:
            raise Unsupported(f"filter table {oid} is outside the physical join")
        rel = self._relationship(self._base_oid, oid)
        if rel is None:
            raise Unsupported(f"filter on {oid}: no direct relationship to the base table")
        ka, kb, r = rel
        other = self.st.table(self.ds, oid).sql_name
        sub = exp.select(kb).from_(_table(other)).where(inner_pred)
        spec = self._rel_join_spec("relationship_semi_join", self._base_oid, oid, ka, kb, r)
        existing = next((s for s, _ in plan.joins if s.join_id == spec.join_id), None)
        if existing is None:
            spec.applied = "when_filter_active"
            spec.for_filters = [fid]
            plan.joins.append((spec, None))
            plan.source_tables.append(self._source_table(oid))
            self._diag("RELATIONSHIP_FILTER_UNVERIFIED", "warning",
                       f"Filter on {other} reaches {plan.base_table} through relationship {r.left_field}={r.right_field} "
                       "(semi-join). Key matching is exact; base rows without a match are excluded only while the "
                       "filter is restricted.", r.source, join_id=spec.join_id)
        else:
            existing.for_filters.append(fid)
        return exp.In(this=ka, query=sub.subquery()), spec.join_id

    def _filter(self, plan: Plan, f: Filter, scope: str):
        ws = plan.worksheet
        try:
            if f.kind == "action":
                return self._action_filter(plan, f)
            ref = f.field
            expr, t, oid = self._filter_expr(ref)
            cap = self._caption(ref)
            if f.kind == "categorical":
                gf = f.groupfilter
                fn = gf.function if gf else None
                if fn == "level-members" and f.enumeration in ("all", None) and not f.members:
                    default = {"all": True, "values": []}
                elif f.members and fn in ("member", "union"):
                    default = {"all": False, "values": [strip_quotes(m) for m in f.members]}
                else:
                    raise Unsupported(f"categorical filter form {fn!r}/{f.enumeration!r} (e.g. exclude, wildcard, "
                                      "condition, top-N) is not reproduced")
                base = self._pname(f, scope)
                pa = self.reg.add(RuntimeParameter(name=f"{base}_all", kind="filter_all", sql_type="BOOLEAN",
                                                   default=default["all"], owner=f.filter_id,
                                                   description=f"true = no restriction on {cap}"))
                pv = self.reg.add(RuntimeParameter(name=f"{base}_values", kind="filter_values", sql_type=f"{t}[]",
                                                   default=default["values"], owner=f.filter_id,
                                                   description=f"selected {cap} values (exact match)"))
                inner = exp.ArrayContains(this=_ph(pv, f"{t}[]"), expression=expr)
                pred, via = self._wrap_related(plan, oid, inner, f.filter_id)
                pred = exp.Paren(this=exp.Or(this=_ph(pa, "BOOLEAN"), expression=pred))
                params = [pa, pv]
                spec = FilterSpec(filter_id=f.filter_id, kind="categorical", scope=scope, field_instance=ref.raw,
                                  field_caption=cap, sql_expression=expr.sql(dialect="duckdb"),
                                  predicate_sql=pred.sql(dialect="duckdb"), via_relationship=via,
                                  runtime_parameters=params, default=default, include_nulls=None, source=f.source)
            elif f.kind == "quantitative":
                rng = f.range or {}
                inc = rng.get("included_values")
                if inc not in ("in-range", "in-range-or-null"):
                    raise Unsupported(f"quantitative filter included-values={inc!r}")
                lo, hi = self._range_value(rng.get("min"), t), self._range_value(rng.get("max"), t)
                base = self._pname(f, scope)
                pa = self.reg.add(RuntimeParameter(name=f"{base}_all", kind="filter_all", sql_type="BOOLEAN",
                                                   default=False, owner=f.filter_id,
                                                   description=f"true = no restriction on {cap}"))
                pmin = self.reg.add(RuntimeParameter(name=f"{base}_min", kind="range_min", sql_type=t, default=_jsonable(lo),
                                                     nullable=True, owner=f.filter_id,
                                                     description=f"lower bound for {cap} (inclusive; null = open)"))
                pmax = self.reg.add(RuntimeParameter(name=f"{base}_max", kind="range_max", sql_type=t, default=_jsonable(hi),
                                                     nullable=True, owner=f.filter_id,
                                                     description=f"upper bound for {cap} (inclusive; null = open)"))
                lo_e, hi_e = _ph(pmin, t), _ph(pmax, t)
                conds = [exp.Or(this=exp.Is(this=lo_e, expression=exp.Null()), expression=exp.GTE(this=expr.copy(), expression=lo_e.copy())),
                         exp.Or(this=exp.Is(this=hi_e, expression=exp.Null()), expression=exp.LTE(this=expr.copy(), expression=hi_e.copy()))]
                inner = exp.and_(*[exp.Paren(this=c) for c in conds])
                if inc == "in-range":
                    inner = exp.and_(exp.Not(this=exp.Is(this=expr.copy(), expression=exp.Null())), inner)
                else:
                    inner = exp.Or(this=exp.Is(this=expr.copy(), expression=exp.Null()), expression=exp.Paren(this=inner))
                pred, via = self._wrap_related(plan, oid, inner, f.filter_id)
                pred = exp.Paren(this=exp.Or(this=_ph(pa, "BOOLEAN"), expression=exp.Paren(this=pred)))
                params = [pa, pmin, pmax]
                spec = FilterSpec(filter_id=f.filter_id, kind="date_range" if t in ("DATE", "TIMESTAMP") else
                                  "quantitative_range", scope=scope, field_instance=ref.raw, field_caption=cap,
                                  sql_expression=expr.sql(dialect="duckdb"), predicate_sql=pred.sql(dialect="duckdb"),
                                  via_relationship=via, runtime_parameters=params,
                                  default={"all": False, "min": _jsonable(lo), "max": _jsonable(hi)},
                                  include_nulls=(inc == "in-range-or-null"), source=f.source)
            else:
                raise Unsupported(f"filter class {f.filter_class!r}")
        except Unsupported as e:
            plan.filters.append((FilterSpec(filter_id=f.filter_id, kind="categorical", scope=scope,
                                            field_instance=f.field.raw, status="unsupported", reason=str(e),
                                            source=f.source), None))
            raise Unsupported(f"filter {f.filter_id} on {f.field.instance}: {e}")
        for p in params:
            self._use_param(p)
        plan.filters.append((spec, pred))
        _ = ws

    def _action_filter(self, plan: Plan, f: Filter):
        action = next((a for a in self.wb.actions if a.name == f.action_name), None)
        level = next((g.level for g in _walk(f.groupfilter) if g.level), None) if f.groupfilter else None
        if action is None or level is None:
            raise Unsupported(f"action filter {f.field.instance} has no resolvable action or level")
        if action.behavior != "filter":
            raise Unsupported(f"action behaviour {action.behavior!r}")
        ref = parse_field_ref(level, default_datasource=f.field.datasource)
        expr, t, oid = self._filter_expr(ref)
        base = "a_" + sanitize(action.name)
        pact = self.reg.add(RuntimeParameter(name=f"{base}_active", kind="action_active", sql_type="BOOLEAN",
                                             default=False, owner=action.name,
                                             description=f"true while marks are selected on '{action.source_worksheet}'"))
        pv = self.reg.add(RuntimeParameter(name=f"{base}_values", kind="action_values", sql_type=f"{t}[]",
                                           default=[], owner=action.name,
                                           description=f"selected {self._caption(ref)} values from '{action.source_worksheet}'"))
        inner = exp.ArrayContains(this=_ph(pv, f"{t}[]"), expression=expr)
        pred, via = self._wrap_related(plan, oid, inner, f.filter_id)
        pred = exp.Paren(this=exp.Or(this=exp.Not(this=_ph(pact, "BOOLEAN")), expression=pred))
        for p in (pact, pv):
            self._use_param(p)
        plan.filters.append((FilterSpec(
            filter_id=action.name, kind="action", scope="action", field_instance=ref.raw,
            field_caption=self._caption(ref), sql_expression=expr.sql(dialect="duckdb"),
            predicate_sql=pred.sql(dialect="duckdb"), via_relationship=via, runtime_parameters=[pact, pv],
            default={"active": False, "values": []}, action_source_worksheet=action.source_worksheet,
            source=f.source), pred))

    def _pname(self, f: Filter, scope: str) -> str:
        inst = sanitize(f.field.instance)
        return f"f_{inst}" if scope == "datasource" else f"wf_{sanitize(f.owner)}_{inst}"

    @staticmethod
    def _range_value(v: Optional[str], t: str):
        if v is None:
            return None
        s = v.strip().strip("#").strip()
        if t == "DATE":
            return _dt.date.fromisoformat(s[:10])
        if t == "TIMESTAMP":
            return _dt.datetime.fromisoformat(s)
        try:
            return float(s) if t == "DOUBLE" else int(float(s))
        except ValueError:
            raise Unsupported(f"range bound {v!r} is not a {t}")

    # ---- sorting -------------------------------------------------------
    def _sorts(self, plan: Plan):
        ws = plan.worksheet
        dims = [d for d, _ in plan.dims]
        meas = {m.field_instance: m for m, _ in plan.measures}
        for s in ws.sorts:
            if s.kind == "manual-sort" and s.field and s.field.special == "measure_names":
                continue  # column order, recorded in measure_names
            if s.kind == "shelf-sort-v2" and s.by_field and s.direction in ("ASC", "DESC"):
                m = meas.get(s.by_field.raw)
                if m is None:
                    t, agg = self.measure_expr(s.by_field)
                    m = Measure(output_name=self._out_name(s.by_field, {x.output_name for x in dims} |
                                                           {x.output_name for x in meas.values()}),
                                caption=self._caption(s.by_field, agg), field_instance=s.by_field.raw,
                                base_field=self._symbol(s.by_field).key, aggregation=agg,
                                sql=t.expr.sql(dialect="duckdb"), hidden=True, used_in=["sort"])
                    plan.measures.append((m, t.expr))
                    meas[m.field_instance] = m
                plan.sort.append(SortSpec(output_name=m.output_name, direction=s.direction, origin="shelf-sort",
                                          source=s.source))
                continue
            self._diag("SORT_NOT_REPRODUCED", "warning", f"{s.kind} sort is not reproduced; rows use the default "
                       "ascending order.", s.source)
        sorted_names = {s.output_name for s in plan.sort}
        defaults = [d for d in dims if d.output_name not in sorted_names]
        for d in defaults:
            plan.sort.append(SortSpec(output_name=d.output_name, direction="ASC", origin="default-ascending"))
        if defaults:
            self._diag("DEFAULT_SORT_ASSUMED", "info",
                       f"Dimensions {[d.output_name for d in defaults]} are ordered ascending with NULLs last; "
                       "Tableau's exact default order (and NULL placement) is not verified.", ws.source)


def _walk(gf):
    if gf is None:
        return
    yield gf
    for c in gf.children:
        yield from _walk(c)


def _jsonable(v):
    if isinstance(v, (_dt.date, _dt.datetime)):
        return v.isoformat()
    return v


def output_schema(plan: Plan, symbols: SymbolTable) -> list[OutputColumn]:
    cols = []
    for d, _ in plan.dims:
        sym = symbols.symbols.get(d.base_field)
        cols.append(OutputColumn(name=d.output_name, role="dimension", caption=d.caption, field_instance=d.field_instance,
                                 semantic_role=sym.semantic_role if sym else None))
    for m, _ in plan.measures:
        cols.append(OutputColumn(name=m.output_name, role="measure", caption=m.caption, field_instance=m.field_instance,
                                 hidden=m.hidden))
    return cols


def aggregations(plan: Plan) -> list[Aggregation]:
    return [Aggregation(output_name=m.output_name, function=m.aggregation,
                        input="*" if m.aggregation == "COUNT_ROWS" else m.base_field) for m, _ in plan.measures]
