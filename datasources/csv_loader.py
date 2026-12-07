"""Safe, schema-checked loading of delimited text files into DuckDB.

Why not ``read_csv(columns={...})``: DuckDB assigns those names *by position*
and ignores the header, so two same-typed columns in a different order would
be silently swapped. This loader instead

1. reads every column as text with the file's own header names,
2. checks the header against the declared schema **by name**
   (missing declared columns are an error; extra columns are reported and ignored),
3. casts each declared column strictly to its declared type - values that do
   not convert are counted and reported, never coerced or dropped,
4. parses dates with an unambiguous rule: ISO if every value is ISO, otherwise
   the workbook locale's day/month order (en_GB -> day first), otherwise an
   explicit ``date_format`` must be configured.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

LOADER_VERSION = "1"

DAY_FIRST_LOCALE_PREFIXES = ("en_GB", "en_AU", "en_NZ", "en_IE", "en_IN", "en_ZA", "fr", "de", "es", "it", "nl",
                             "pt", "da", "sv", "nb", "fi", "pl", "cs", "ru", "tr")
MONTH_FIRST_LOCALES = ("en_US",)
TIME_SUFFIXES = ("", " %H:%M:%S", " %H:%M")


@dataclass
class ColumnSpec:
    name: str
    sql_type: str  # VARCHAR / BIGINT / DOUBLE / DATE / TIMESTAMP / BOOLEAN


@dataclass
class TableSpec:
    sql_name: str
    file_name: str
    columns: list[ColumnSpec]
    separator: str = ","
    header: bool = True
    locale: Optional[str] = None
    charset: str = "UTF-8"


@dataclass
class ColumnReport:
    name: str
    declared_type: str
    date_format: Optional[str] = None
    date_format_basis: Optional[str] = None
    non_null: int = 0
    failed: int = 0
    failed_examples: list[str] = field(default_factory=list)


@dataclass
class LoadReport:
    table: str
    file_name: str
    ok: bool
    sha256: Optional[str] = None
    rows: Optional[int] = None
    header: list[str] = field(default_factory=list)
    missing_columns: list[str] = field(default_factory=list)
    extra_columns: list[str] = field(default_factory=list)
    columns: list[ColumnReport] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def as_dict(self, include_examples: bool = True) -> dict[str, Any]:
        return {
            "table": self.table, "file": self.file_name, "ok": self.ok, "sha256": self.sha256, "rows": self.rows,
            "missing_columns": self.missing_columns, "extra_columns": self.extra_columns,
            "columns": [{"name": c.name, "declared_type": c.declared_type, "date_format": c.date_format,
                         "date_format_basis": c.date_format_basis, "non_null": c.non_null, "failed": c.failed,
                         **({"failed_examples": c.failed_examples} if include_examples else {})}
                        for c in self.columns],
            "problems": self.problems,
        }


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _date_candidates(sql_type: str, locale: Optional[str]) -> list[tuple[str, str]]:
    times = TIME_SUFFIXES if sql_type == "TIMESTAMP" else ("",)
    out = [("%Y-%m-%d" + t, "ISO 8601") for t in times]
    loc = locale or ""
    if loc.startswith(DAY_FIRST_LOCALE_PREFIXES):
        for sep in ("/", "-", "."):
            out += [(f"%d{sep}%m{sep}%Y" + t, f"day-first (workbook locale {loc})") for t in times]
    elif loc in MONTH_FIRST_LOCALES:
        for sep in ("/", "-"):
            out += [(f"%m{sep}%d{sep}%Y" + t, f"month-first (workbook locale {loc})") for t in times]
    return out


def load_table(con, spec: TableSpec, path: Path, date_format: Optional[str] = None,
               max_examples: int = 3) -> LoadReport:
    """Create table ``spec.sql_name`` in ``con`` from ``path``; returns a report (``ok`` False => not created)."""
    rep = LoadReport(table=spec.sql_name, file_name=spec.file_name, ok=False)
    if not path.is_file():
        rep.problems.append("file not found")
        return rep
    rep.sha256 = file_sha256(path)
    raw = f"__raw_{spec.sql_name}"
    try:
        con.execute(
            f"CREATE TEMP TABLE {_q(raw)} AS SELECT * FROM read_csv(?, header=?, delim=?, all_varchar=true, "
            "auto_detect=true, encoding='utf-8')", [str(path), spec.header, spec.separator])
    except Exception as e:  # noqa: BLE001
        rep.problems.append(f"file could not be read as delimited text: {type(e).__name__}")
        return rep
    try:
        rep.header = [r[0] for r in con.execute(f"DESCRIBE {_q(raw)}").fetchall()]
        declared = [c.name for c in spec.columns]
        rep.missing_columns = [c for c in declared if c not in rep.header]
        rep.extra_columns = [c for c in rep.header if c not in declared]
        if rep.missing_columns:
            rep.problems.append(f"declared columns missing from the file header: {rep.missing_columns}")
            return rep
        selects = []
        for c in spec.columns:
            cr = ColumnReport(name=c.name, declared_type=c.sql_type)
            src = f"NULLIF({_q(c.name)}, '')" if c.sql_type != "VARCHAR" else _q(c.name)
            if c.sql_type in ("DATE", "TIMESTAMP"):
                fmt, basis = _choose_date_format(con, raw, c, spec.locale, date_format)
                cr.date_format, cr.date_format_basis = fmt, basis
                if fmt is None:
                    rep.problems.append(f"column {c.name!r}: {basis}")
                    rep.columns.append(cr)
                    continue
                conv = f"CAST(TRY_STRPTIME({src}, '{fmt}') AS {c.sql_type})"
            elif c.sql_type == "VARCHAR":
                conv = src
            else:
                conv = f"TRY_CAST({src} AS {c.sql_type})"
            row = con.execute(f"SELECT COUNT({src}), COUNT({src}) - COUNT({conv}) FROM {_q(raw)}").fetchone()
            cr.non_null, cr.failed = int(row[0]), int(row[1])
            if cr.failed:
                ex = con.execute(f"SELECT DISTINCT {src} FROM {_q(raw)} WHERE {src} IS NOT NULL AND {conv} IS NULL "
                                 f"ORDER BY 1 LIMIT {int(max_examples)}").fetchall()
                cr.failed_examples = [str(x[0]) for x in ex]
                rep.problems.append(f"column {c.name!r}: {cr.failed} value(s) do not convert to {c.sql_type}")
            rep.columns.append(cr)
            selects.append(f"{conv} AS {_q(c.name)}")
        if rep.problems:
            return rep
        con.execute(f"CREATE TABLE {_q(spec.sql_name)} AS SELECT {', '.join(selects)} FROM {_q(raw)}")
        rep.rows = con.execute(f"SELECT COUNT(*) FROM {_q(spec.sql_name)}").fetchone()[0]
        rep.ok = True
        return rep
    finally:
        con.execute(f"DROP TABLE IF EXISTS {_q(raw)}")


def _choose_date_format(con, raw: str, c: ColumnSpec, locale: Optional[str], override: Optional[str]):
    src = f"NULLIF({_q(c.name)}, '')"
    if override:
        candidates = [(override, "configured date_format")]
    else:
        candidates = _date_candidates(c.sql_type, locale)
    total = con.execute(f"SELECT COUNT({src}) FROM {_q(raw)}").fetchone()[0]
    if total == 0:
        return candidates[0][0], f"{candidates[0][1]} (column is empty)"
    for fmt, basis in candidates:
        bad = con.execute(f"SELECT COUNT(*) FROM {_q(raw)} WHERE {src} IS NOT NULL AND "
                          f"TRY_STRPTIME({src}, '{fmt}') IS NULL").fetchone()[0]
        if bad == 0:
            return fmt, basis
    if override:
        return override, "configured date_format"  # failures are then counted per value
    return None, (f"no unambiguous date format fits every value (locale {locale!r}); configure date_format "
                  "for this workbook")


def spec_from_source_table(st: Any) -> TableSpec:
    """Build a TableSpec from a Phase 3 SourceTable (duck-typed to avoid a hard dependency)."""
    tf = st.text_format or {}
    return TableSpec(sql_name=st.sql_name, file_name=st.tableau_name,
                     columns=[ColumnSpec(name=c.name, sql_type=c.sql_type or "VARCHAR") for c in st.columns],
                     separator=tf.get("separator", ","), header=tf.get("header", "yes") == "yes",
                     locale=tf.get("locale"), charset=tf.get("character-set", "UTF-8"))


def load_tables(con, specs: Sequence[TableSpec], data_dir: Path, date_format: Optional[str] = None
                ) -> list[LoadReport]:
    return [load_table(con, s, data_dir / s.file_name, date_format) for s in specs]
