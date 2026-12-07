"""Field resolution: Tableau field references -> typed symbols.

Built only from the Phase 1 workbook IR. Keys are ``[datasource].[field]`` so
the same name in two datasources never collides.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from extractor.parse_workbook import split_brackets
from extractor.schema import Calculation, Datasource, Parameter, PhysicalTable, Workbook

PARAMETERS_DS = "Parameters"
TABLE_OBJECT_PREFIX = "__tableau_internal_object_id__"

TABLEAU_TO_SQL = {"string": "VARCHAR", "integer": "BIGINT", "real": "DOUBLE", "date": "DATE",
                  "datetime": "TIMESTAMP", "boolean": "BOOLEAN"}


def sanitize(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower()
    return s or "x"


def sql_type(tableau_type: Optional[str]) -> Optional[str]:
    return TABLEAU_TO_SQL.get(tableau_type or "")


@dataclass
class Symbol:
    key: str
    name: str  # field name without brackets
    caption: str
    kind: str  # physical | calculation | group | table_count | parameter | unknown
    datasource: str
    datatype: Optional[str] = None
    role: Optional[str] = None
    table_object_id: Optional[str] = None
    column: Optional[str] = None
    semantic_role: Optional[str] = None
    collation: dict = field(default_factory=dict)
    calculation: Optional[Calculation] = None
    parameter: Optional[Parameter] = None


@dataclass
class TableInfo:
    object_id: str
    table: PhysicalTable
    sql_name: str


class SymbolTable:
    def __init__(self, wb: Workbook):
        self.wb = wb
        self.symbols: dict[str, Symbol] = {}
        self.tables: dict[str, dict[str, TableInfo]] = {}  # datasource -> object_id -> TableInfo
        self.datasources: dict[str, Datasource] = {d.datasource_id: d for d in wb.datasources}
        for ds in wb.datasources:
            if ds.is_parameters:
                continue
            self._index_datasource(ds)
        for p in wb.parameters:
            name = split_brackets(p.name)[-1]
            self.symbols[p.parameter_id] = Symbol(
                key=p.parameter_id, name=name, caption=p.caption or name, kind="parameter",
                datasource=PARAMETERS_DS, datatype=p.datatype, parameter=p)

    # ------------------------------------------------------------------
    def _index_datasource(self, ds: Datasource) -> None:
        used: set[str] = set()
        infos: dict[str, TableInfo] = {}
        for t in ds.tables:
            oid = t.object_id or t.name
            base = sanitize(t.name)
            sql_name, i = base, 2
            while sql_name in used:
                sql_name, i = f"{base}_{i}", i + 1
            used.add(sql_name)
            infos[oid] = TableInfo(object_id=oid, table=t, sql_name=sql_name)
        self.tables[ds.datasource_id] = infos
        by_table_name = {i.table.name: i.object_id for i in infos.values()}
        calcs = {c.field: c for c in ds.calculations}

        for f in ds.fields:
            parts = split_brackets(f.name)
            name = parts[-1]
            key = self.key(ds.datasource_id, name)
            if f.origin == "table_object" or (len(parts) == 2 and parts[0] == TABLE_OBJECT_PREFIX):
                self.symbols[key] = Symbol(key=key, name=name, caption=f.caption or name, kind="table_count",
                                           datasource=ds.datasource_id, datatype="integer",
                                           table_object_id=name)
                continue
            calc = calcs.get(f.name)
            if calc is not None:
                kind = "group" if calc.calc_class == "categorical-bin" else "calculation"
            elif f.origin == "physical":
                kind = "physical"
            else:
                kind = "unknown"
            oid = f.object_id or by_table_name.get(f.table or "")
            self.symbols[key] = Symbol(
                key=key, name=name, caption=f.caption or name, kind=kind, datasource=ds.datasource_id,
                datatype=f.datatype, role=f.role, table_object_id=oid if kind == "physical" else None,
                column=(f.remote_name or name) if kind == "physical" else None,
                semantic_role=f.semantic_role, collation=dict(f.collation), calculation=calc)
        # calculations that have no matching <column> entry in fields
        for c in ds.calculations:
            name = split_brackets(c.field)[-1]
            key = self.key(ds.datasource_id, name)
            if key not in self.symbols:
                self.symbols[key] = Symbol(
                    key=key, name=name, caption=c.caption or name,
                    kind="group" if c.calc_class == "categorical-bin" else "calculation",
                    datasource=ds.datasource_id, datatype=c.datatype, role=c.role, calculation=c)

    # ------------------------------------------------------------------
    @staticmethod
    def key(datasource: str, name: str) -> str:
        return f"[{datasource}].[{name}]"

    def resolve(self, datasource: str, name: str) -> Optional[Symbol]:
        return self.symbols.get(self.key(datasource, name))

    def resolve_formula_ref(self, datasource: str, ref: str) -> Optional[Symbol]:
        """A bracketed formula token such as ``[rating]`` or ``[Parameters].[Parameter 1]``."""
        parts = split_brackets(ref)
        if len(parts) >= 2:
            return self.resolve(parts[0], parts[-1])
        return self.resolve(datasource, parts[0])

    def table(self, datasource: str, object_id: str) -> Optional[TableInfo]:
        return self.tables.get(datasource, {}).get(object_id)

    def table_by_name(self, datasource: str, tableau_name: str) -> Optional[TableInfo]:
        return next((t for t in self.tables.get(datasource, {}).values() if t.table.name == tableau_name), None)

    def parameter_placeholder(self, param: Parameter) -> str:
        return "p_" + sanitize(split_brackets(param.name)[-1])
