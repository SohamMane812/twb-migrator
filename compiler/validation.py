"""SQL validation at increasing confidence levels.

1. syntax       - SQLGlot parses the SQL in the dialect and re-renders it identically.
2. schema-bound - DuckDB binds and runs it against *empty* tables created from
                  the declared TWB schema (no rows, nothing invented). This proves
                  every table/column/type/placeholder resolves and yields the
                  result column names and types.
3. execution    - only when real data files are supplied (or a clearly labelled
                  synthetic fixture in tests): tables are loaded and the query runs.
Results are never compared against Tableau here: no Tableau output exists.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import duckdb
import sqlglot

from datasources import load_table, spec_from_source_table

from .bindings import bind
from .query_schema import SQL_DIALECT, QueryObject, RuntimeParameter, SourceTable


def syntax_check(sql: str) -> tuple[bool, Optional[str]]:
    try:
        tree = sqlglot.parse_one(sql, read=SQL_DIALECT)
    except Exception as e:  # noqa: BLE001
        return False, str(e).splitlines()[0]
    again = tree.sql(dialect=SQL_DIALECT, pretty=True)
    if again != sql:
        return False, "SQL does not re-render identically after parsing"
    return True, None


def _create_empty(con, t: SourceTable) -> None:
    cols = ", ".join(f'"{c.name}" {c.sql_type or "VARCHAR"}' for c in t.columns)
    con.execute(f'CREATE TABLE "{t.sql_name}" ({cols})')


def load_csv(con, t: SourceTable, path: Path, date_format: Optional[str] = None) -> int:
    """Load one source table by column *name* with strict types (see datasources.csv_loader)."""
    rep = load_table(con, spec_from_source_table(t), path, date_format)
    if not rep.ok:
        raise ValueError(f"{t.tableau_name}: {'; '.join(rep.problems)}")
    return rep.rows


def schema_bind(q: QueryObject, sql: str, specs: list[RuntimeParameter]) -> dict[str, Any]:
    if any(t.relation_type == "text" for t in q.source_tables):
        return {"ok": False, "reason": "custom SQL reads tables outside the TWB metadata; cannot bind without the database"}
    con = duckdb.connect()
    try:
        for t in q.source_tables:
            _create_empty(con, t)
        cur = con.execute(sql, bind(specs))
        cols = [[d[0], str(d[1])] for d in cur.description]  # JSON-native
        rows = cur.fetchall()
        return {"ok": True, "columns": cols, "rows_on_empty_tables": len(rows)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": str(e).splitlines()[0]}
    finally:
        con.close()


def execute(q: QueryObject, sql: str, specs: list[RuntimeParameter], data_dir: Path,
            values: Optional[dict] = None, date_format: Optional[str] = None) -> dict[str, Any]:
    missing = [t.tableau_name for t in q.source_tables
               if t.relation_type == "table" and not (data_dir / t.tableau_name).is_file()]
    if any(t.relation_type == "text" for t in q.source_tables):
        return {"ok": False, "reason": "custom SQL requires the original database"}
    if missing:
        return {"ok": False, "reason": f"data files not found in {data_dir.name}/: {missing}"}
    params = bind(specs, values)  # BindingError propagates: a rejected value is the caller's error
    con = duckdb.connect()
    try:
        loaded = {t.tableau_name: load_csv(con, t, data_dir / t.tableau_name, date_format) for t in q.source_tables}
        cur = con.execute(sql, params)
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        return {"ok": True, "loaded_rows": loaded, "row_count": len(rows), "rows": rows}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": str(e).splitlines()[0]}
    finally:
        con.close()
