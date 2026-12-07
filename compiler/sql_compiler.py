"""Plan -> SQL text (DuckDB dialect) via the SQLGlot AST.

The SQL is parameterized: every runtime value is a ``$name`` placeholder cast
to its declared type. ``display_sql`` substitutes defaults as literals for
reading only; it is never executed.
"""
from __future__ import annotations

import datetime as dt
import hashlib
from typing import Any

from sqlglot import exp

from .query_planner import Plan
from .query_schema import SQL_DIALECT, RuntimeParameter


def build_select(plan: Plan) -> exp.Select:
    cols = [e.copy().as_(d.output_name, quoted=True) for d, e in plan.dims]
    cols += [e.copy().as_(m.output_name, quoted=True) for m, e in plan.measures]
    sel = exp.select(*cols).from_(plan.from_.copy())
    for name, cte in plan.ctes:
        sel = sel.with_(exp.to_identifier(name, quoted=True), as_=cte.copy())
    for _, j in plan.joins:
        if j is not None:
            sel = sel.join(j.copy())
    preds = [p for _, p in plan.filters if p is not None]
    if preds:
        sel = sel.where(exp.and_(*[p.copy() for p in preds]))
    if plan.dims:
        sel = sel.group_by(*[exp.Literal.number(i + 1) for i in range(len(plan.dims))])
    if plan.sort:
        sel = sel.order_by(*[exp.Ordered(this=exp.column(s.output_name, quoted=True), desc=s.direction == "DESC",
                                         nulls_first=False) for s in plan.sort])
    return sel


def render(plan: Plan) -> str:
    return build_select(plan).sql(dialect=SQL_DIALECT, pretty=True)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _literal(v: Any, sql_type: str) -> exp.Expression:
    if v is None:
        return exp.Null()
    if sql_type.endswith("[]"):
        inner = sql_type[:-2]
        return exp.Array(expressions=[_literal(x, inner) for x in v])
    if isinstance(v, bool) or sql_type == "BOOLEAN":
        return exp.Boolean(this=bool(v))
    if sql_type in ("DATE", "TIMESTAMP"):
        return exp.Literal.string(v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else str(v))
    if isinstance(v, (int, float)):
        return exp.Literal.number(v)
    return exp.Literal.string(str(v))


def display_sql(sql: str, params: dict[str, RuntimeParameter], values: dict[str, Any]) -> str:
    import sqlglot
    tree = sqlglot.parse_one(sql, read=SQL_DIALECT)

    def sub(node):
        if isinstance(node, exp.Placeholder) and node.name in params:
            p = params[node.name]
            return _literal(values.get(node.name, p.default), p.sql_type)
        return node

    return tree.transform(sub).sql(dialect=SQL_DIALECT, pretty=True)
