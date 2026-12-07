"""Data source registration and read-only connections.

A *connector* turns a Tableau connection class into something DuckDB can query.
Only the CSV connector (Tableau ``textscan``) exists in Phase 4; other classes
report ``database_connection_required`` so new connectors can be added later by
registering them in ``CONNECTORS``.

For each (workbook, datasource) the manager

1. finds every source table the datasource's queries need (from query_objects.json),
2. looks for each file *by its Tableau name* inside the configured data folder only,
3. loads present files with the schema-checked loader (by-name columns, strict
   types, workbook-locale dates) into a DuckDB file in the cache folder,
4. reopens that file ``read_only`` with external file access disabled and the
   configuration locked, so queries cannot write, read other files or change settings.

The build is redone only when a data file's size or modification time changes.
"""
from __future__ import annotations

import hashlib
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import duckdb

from compiler.query_schema import QueryObject, SourceTable
from datasources import load_table, spec_from_source_table
from datasources.csv_loader import LOADER_VERSION, LoadReport

from .catalog import WorkbookBundle
from .config import Settings

CONNECTORS = {"textscan": "csv"}  # Tableau connection class -> connector kind


@dataclass
class TableStatus:
    sql_name: str
    tableau_name: str
    state: str  # loaded | missing | schema_mismatch | database_connection_required | no_data_dir
    connector: Optional[str] = None
    report: Optional[LoadReport] = None


@dataclass
class DataSourceState:
    key: tuple[str, str]
    signature: tuple
    db_path: Optional[Path]
    con: Optional[duckdb.DuckDBPyConnection]
    tables: dict[str, TableStatus] = field(default_factory=dict)


class DataSourceManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._states: dict[tuple[str, str], DataSourceState] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    def source_tables(self, b: WorkbookBundle, datasource_id: str) -> list[SourceTable]:
        seen: dict[str, SourceTable] = {}
        for q in b.queries.queries:
            if q.datasource_id == datasource_id:
                for t in q.source_tables:
                    seen.setdefault(t.sql_name, t)
        return [seen[k] for k in sorted(seen)]

    def _connector(self, b: WorkbookBundle, datasource_id: str, t: SourceTable) -> Optional[str]:
        if t.relation_type == "text":
            return None
        ds = next((d for d in b.workbook.datasources if d.datasource_id == datasource_id), None)
        pt = next((x for x in ds.tables if x.name == t.tableau_name), None) if ds else None
        conn = next((c for c in ds.connections if pt and c.name == pt.connection), None) if ds else None
        return CONNECTORS.get(conn.connection_class) if conn else None

    def _signature(self, b: WorkbookBundle, tables: list[SourceTable]) -> tuple:
        d = b.config.data_dir
        sig = [LOADER_VERSION, b.config.date_format or ""]
        for t in tables:
            p = d / t.tableau_name if d else None
            if p is not None and p.is_file():
                st = p.stat()
                sig.append((t.tableau_name, st.st_size, st.st_mtime_ns))
            else:
                sig.append((t.tableau_name, None))
        return tuple(sig)

    def state(self, b: WorkbookBundle, datasource_id: str) -> DataSourceState:
        key = (b.id, datasource_id)
        tables = self.source_tables(b, datasource_id)
        sig = self._signature(b, tables)
        with self._lock:
            cur = self._states.get(key)
            if cur is not None and cur.signature == sig:
                return cur
            if cur is not None:
                self._close(cur)
            new = self._build(b, datasource_id, tables, sig)
            self._states[key] = new
            return new

    def _build(self, b, datasource_id, tables, sig) -> DataSourceState:
        st = DataSourceState(key=(b.id, datasource_id), signature=sig, db_path=None, con=None)
        loadable = []
        for t in tables:
            conn = self._connector(b, datasource_id, t)
            if conn is None:
                st.tables[t.sql_name] = TableStatus(t.sql_name, t.tableau_name, "database_connection_required")
            elif b.config.data_dir is None:
                st.tables[t.sql_name] = TableStatus(t.sql_name, t.tableau_name, "no_data_dir", conn)
            elif not (b.config.data_dir / t.tableau_name).is_file():
                st.tables[t.sql_name] = TableStatus(t.sql_name, t.tableau_name, "missing", conn)
            else:
                loadable.append((t, conn))
        if not loadable:
            return st
        digest = hashlib.sha256(repr((b.id, datasource_id, sig)).encode()).hexdigest()[:16]
        cache = self.settings.cache_dir / b.id
        cache.mkdir(parents=True, exist_ok=True)
        prefix = "ds_" + hashlib.sha256(datasource_id.encode()).hexdigest()[:10]
        for old in cache.glob(f"{prefix}-*.duckdb*"):  # only this datasource's previous builds
            try:
                old.unlink()
            except OSError:
                pass  # still locked (e.g. another process on Windows); build under a fresh name
        path = cache / f"{prefix}-{digest}.duckdb"
        if path.exists():
            path = cache / f"{prefix}-{digest}-{uuid.uuid4().hex[:8]}.duckdb"
        w = duckdb.connect(str(path))
        try:
            for t, conn in loadable:
                rep = load_table(w, spec_from_source_table(t), b.config.data_dir / t.tableau_name, b.config.date_format)
                st.tables[t.sql_name] = TableStatus(t.sql_name, t.tableau_name,
                                                    "loaded" if rep.ok else "schema_mismatch", conn, rep)
            w.execute("CHECKPOINT")
        finally:
            w.close()
        st.db_path = path
        st.con = duckdb.connect(str(path), read_only=True,
                                config={"enable_external_access": False, "lock_configuration": True})
        return st

    @staticmethod
    def _close(st: DataSourceState) -> None:
        if st.con is not None:
            try:
                st.con.close()
            except Exception:  # noqa: BLE001
                pass

    def close(self) -> None:
        with self._lock:
            for s in self._states.values():
                self._close(s)
            self._states.clear()

    # ------------------------------------------------------------------
    def readiness(self, b: WorkbookBundle, q: QueryObject) -> dict:
        st = self.state(b, q.datasource_id)
        need = [t.sql_name for t in q.source_tables]
        rows = [st.tables[n] for n in need if n in st.tables]
        return {
            "ready": bool(rows) and all(r.state == "loaded" for r in rows) and len(rows) == len(need),
            "data_label": b.config.data_label,
            "data_dir_configured": b.config.data_dir is not None,
            "tables": [{"table": r.tableau_name, "sql_name": r.sql_name, "state": r.state,
                        **({"rows": r.report.rows, "sha256": r.report.sha256} if r.report and r.report.ok else {})}
                       for r in rows],
        }
