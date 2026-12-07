"""Datasource, parameter and shared-filter extraction."""
from __future__ import annotations

from typing import Any, Optional

from lxml import etree

from .parse_workbook import (
    TwbDocument, attrs, formula_field_refs, parse_field_ref, strip_quotes, to_bool,
)
from .schema import (
    ActionGroup, Bin, Calculation, Connection, Datasource, DatasourceField, Extract,
    Filter, GroupFilter, Parameter, ParameterMember, PhysicalColumn, PhysicalJoin, PhysicalTable,
    Relationship, Union,
)

FILE_CONNECTION_CLASSES = {"textscan", "excel-direct", "excel", "hyper", "dataengine", "ogrdirect", "json"}


# --------------------------------------------------------------------------
# Filters (shared by worksheet and shared-view extraction)
# --------------------------------------------------------------------------
def _groupfilter(el: etree._Element) -> GroupFilter:
    a = attrs(el)
    return GroupFilter(
        function=a.get("function"), level=a.get("level"), member=a.get("member"),
        attributes=a, children=[_groupfilter(c) for c in el.findall("groupfilter")],
    )


def _walk_gf(gf: GroupFilter):
    yield gf
    for c in gf.children:
        yield from _walk_gf(c)


def build_filter(doc: TwbDocument, el: etree._Element, *, filter_id: str,
                 scope: str, owner: str) -> Filter:
    a = attrs(el)
    field = parse_field_ref(a["column"])
    gf_el = el.find("groupfilter")
    gf = _groupfilter(gf_el) if gf_el is not None else None

    action_name = enumeration = None
    members: list[str] = []
    if gf is not None:
        for g in _walk_gf(gf):
            action_name = action_name or g.attributes.get("user:ui-action-filter")
            enumeration = enumeration or g.attributes.get("user:ui-enumeration")
            if g.function == "member" and g.member is not None:
                members.append(g.member)

    rng = None
    if el.find("min") is not None or el.find("max") is not None or a.get("included-values"):
        rng = {"min": el.findtext("min"), "max": el.findtext("max"),
               "included_values": a.get("included-values")}

    if action_name:
        kind = "action"
    elif field.special == "measure_names":
        kind = "measure_names"
    elif a.get("class") in ("categorical", "quantitative"):
        kind = a["class"]
    else:
        kind = "other"

    return Filter(filter_id=filter_id, scope=scope, owner=owner, field=field,
                  filter_class=a.get("class"), kind=kind, action_name=action_name,
                  enumeration=enumeration, members=members, range=rng, groupfilter=gf,
                  attributes=a, source=doc.ref(el))


def extract_shared_filters(doc: TwbDocument) -> list[Filter]:
    """<shared-views> filters apply to every sheet using that datasource
    (Tableau's "All using this data source" filter scope)."""
    out = []
    for sv in doc.root.findall("./shared-views/shared-view"):
        ds = sv.get("name")
        for i, f in enumerate(sv.findall("filter"), 1):
            out.append(build_filter(doc, f, filter_id=f"shared:{ds}:{i}", scope="datasource", owner=ds))
    return out


# --------------------------------------------------------------------------
# Datasources
# --------------------------------------------------------------------------
def _bins(calc: etree._Element) -> list[Bin]:
    bins = []
    for b in calc.findall("bin"):
        raw_members = [v.text or "" for v in b.findall("value")]
        bins.append(Bin(value=strip_quotes(b.get("value")) or "", value_raw=b.get("value") or "",
                        default_name=b.get("default-name"),
                        members=[strip_quotes(m) or "" for m in raw_members], members_raw=raw_members))
    return bins


def _calculation(doc: TwbDocument, col: etree._Element, ds_id: str) -> Calculation:
    calc = col.find("calculation")
    formula = calc.get("formula")
    refs = formula_field_refs(formula)
    params = [r for r in refs if r.startswith("[Parameters].")]
    notes = []
    if calc.get("class") == "categorical-bin":
        notes.append("Tableau group (categorical-bin). Members are matched exactly (case- and "
                     "whitespace-sensitive). Tableau's documented default is that values not listed in any "
                     "bin keep their own value as the label; no 'Other' bin is declared here. "
                     "Coverage must be validated against the source data.")
    return Calculation(
        field=col.get("name"), caption=col.get("caption"), datasource=ds_id,
        calc_class=calc.get("class"), datatype=col.get("datatype"), role=col.get("role"),
        type=col.get("type"), formula=formula, base_column=calc.get("column"),
        bins=_bins(calc), referenced_fields=refs, references_parameters=params,
        notes=notes, source=doc.ref(col),
    )


def _tables(doc: TwbDocument, ds: etree._Element, connections: dict[str, Connection],
            object_ids: dict[str, str]) -> list[PhysicalTable]:
    tables, seen = [], set()
    conn = ds.find("connection")
    if conn is None:
        return tables
    for rel in conn.iter("relation"):
        if rel.get("type") not in ("table", "text") or rel.get("name") in seen:
            continue
        seen.add(rel.get("name"))
        cols_el = rel.find("columns")
        cols = [PhysicalColumn(name=c.get("name"), datatype=c.get("datatype"),
                               ordinal=int(c.get("ordinal")) if c.get("ordinal") else None)
                for c in (cols_el.findall("column") if cols_el is not None else [])]
        c = connections.get(rel.get("connection") or "")
        declared = None
        availability = "unknown"
        if c is not None and c.connection_class in FILE_CONNECTION_CLASSES:
            declared = f"{c.directory.rstrip('/')}/{rel.get('name')}" if c.directory else rel.get("name")
            availability = "not_embedded"  # a .twb never contains file data
        tables.append(PhysicalTable(
            name=rel.get("name"), table=rel.get("table"), connection=rel.get("connection"),
            object_id=object_ids.get(rel.get("name")), columns=cols,
            text_format=attrs(cols_el) if cols_el is not None else {},
            declared_location=declared, data_availability=availability,
            relation_type=rel.get("type"),
            custom_sql=rel.text if rel.get("type") == "text" else None,  # verbatim, not stripped
            source=doc.ref(rel)))
    return tables


def _expression_tree(el) -> dict:
    """<expression op='='><expression op='[a].[b]'/>...</expression> -> {op, args}."""
    return {"op": el.get("op"), "args": [_expression_tree(c) for c in el.findall("expression")]}


def _physical_joins(doc: TwbDocument, ds: etree._Element) -> tuple[list[PhysicalJoin], list[Union]]:
    joins, unions = [], []
    conn = ds.find("connection")
    if conn is None:
        return joins, unions

    def label(rel):
        if rel.get("type") in ("table", "text"):
            return rel.get("name")
        return f"{rel.get('type')}@{doc.tree.getpath(rel)}"

    for rel in conn.iter("relation"):
        kids = rel.findall("relation")
        names = [r.get("name") for r in rel.iter("relation") if r.get("type") in ("table", "text")]
        if rel.get("type") == "join":
            exp = rel.find("./clause/expression")
            joins.append(PhysicalJoin(join_type=rel.get("join"),
                                      expression=_expression_tree(exp) if exp is not None else None,
                                      left=label(kids[0]) if len(kids) > 0 else None,
                                      right=label(kids[1]) if len(kids) > 1 else None,
                                      tables=names, source=doc.ref(rel)))
        elif rel.get("type") == "union":
            unions.append(Union(tables=names, source=doc.ref(rel)))
    return joins, unions


def _fields(doc: TwbDocument, ds: etree._Element, tables: list[PhysicalTable]) -> list[DatasourceField]:
    by_name: dict[str, DatasourceField] = {}
    table_by_parent = {f"[{t.name}]": t.name for t in tables}

    # Physical metadata (live connection)
    for m in ds.findall("./connection/metadata-records/metadata-record[@class='column']"):
        local = m.findtext("local-name")
        by_name[local] = DatasourceField(
            name=local, datatype=m.findtext("local-type"), origin="physical",
            table=table_by_parent.get(m.findtext("parent-name") or "", m.findtext("parent-name")),
            object_id=(m.findtext("object-id") or "").strip("[]") or None,
            remote_name=m.findtext("remote-name"), default_aggregation=m.findtext("aggregation"),
            contains_null=to_bool(m.findtext("contains-null")),
            collation=attrs(m.find("collation")) if m.find("collation") is not None else {},
            sources=[doc.ref(m)])

    # Extract metadata: profiling hints only (approximate, from Tableau's last extract).
    # Matched on (object-id, local-name) so same-named columns in different
    # tables cannot be confused.
    by_obj = {(f.object_id, f.name): f for f in by_name.values()}
    for m in ds.findall("./extract/connection/metadata-records/metadata-record[@class='column']"):
        key = ((m.findtext("object-id") or "").strip("[]") or None, m.findtext("local-name"))
        f = by_obj.get(key)
        if f is None:
            continue
        hints: dict[str, Any] = {"hint_source": "Tableau extract metadata-record (approximate; not validated data)"}
        if m.findtext("approx-count"):
            hints["approx_distinct_count"] = int(m.findtext("approx-count"))
        if m.findtext("contains-null") is not None:
            hints["extract_contains_null"] = to_bool(m.findtext("contains-null"))
        f.profiling_hints = hints
        f.sources.append(doc.ref(m))

    # Logical columns (captions, roles, calcs)
    for col in ds.findall("column"):
        name = col.get("name")
        a = attrs(col)
        calc = col.find("calculation")
        if a.get("datatype") == "table":
            origin = "table_object"
        elif calc is not None and calc.get("class") == "categorical-bin":
            origin = "group"
        elif calc is not None:
            origin = "calculated"
        else:
            origin = "physical" if name in by_name else "declared"
        f = by_name.get(name) or DatasourceField(name=name, origin=origin)
        f.origin = origin
        f.caption = a.get("caption", f.caption)
        f.datatype = a.get("datatype", f.datatype)
        f.role, f.type = a.get("role"), a.get("type")
        f.semantic_role = a.get("semantic-role")
        f.hidden = to_bool(a.get("hidden"))
        f.sources.append(doc.ref(col))
        by_name[name] = f
    return list(by_name.values())


def _relationships(doc: TwbDocument, ds: etree._Element) -> list[Relationship]:
    objects = {o.get("id"): o.get("caption") for o in ds.findall("./object-graph/objects/object")}
    out = []
    for rel in ds.findall("./object-graph/relationships/relationship"):
        exp = rel.find("expression")
        ops = exp.findall("expression") if exp is not None else []
        fe, se = rel.find("first-end-point"), rel.find("second-end-point")
        lo = fe.get("object-id") if fe is not None else None
        ro = se.get("object-id") if se is not None else None
        notes = ["Tableau logical relationship (join type and cardinality resolved per query at runtime); "
                 "not equivalent to a fixed physical join - validate cardinality against data."]
        if exp is not None and (len(ops) != 2 or exp.get("op") != "="):
            notes.append("Non-simple relationship expression; kept raw.")
        out.append(Relationship(
            left_endpoint=attrs(fe) if fe is not None else {},
            right_endpoint=attrs(se) if se is not None else {},
            operator=exp.get("op") if exp is not None else None,
            left_field=ops[0].get("op") if len(ops) > 0 else None,
            right_field=ops[1].get("op") if len(ops) > 1 else None,
            left_object_id=lo, right_object_id=ro,
            left_table=objects.get(lo), right_table=objects.get(ro),
            notes=notes, source=doc.ref(rel)))
    return out


def _parameters(doc: TwbDocument, ds: etree._Element) -> list[Parameter]:
    out = []
    for col in ds.findall("./column[@param-domain-type]"):
        rng = None
        r = col.find("range")
        if r is not None:
            rng = {k: r.get(k) for k in ("min", "max", "granularity")}
        aliases = {a.get("key"): a.get("value") for a in col.findall("./aliases/alias")}
        members = [ParameterMember(value=strip_quotes(m.get("value")) or "", value_raw=m.get("value") or "",
                                   alias=m.get("alias") or aliases.get(m.get("value")))
                   for m in col.findall("./members/member")]
        out.append(Parameter(
            parameter_id=f"[{ds.get('name')}].{col.get('name')}", name=col.get("name"),
            caption=col.get("caption"), datatype=col.get("datatype"),
            domain_type=col.get("param-domain-type"),
            current_value=strip_quotes(col.get("value")), current_value_raw=col.get("value"),
            members=members, range=rng, source=doc.ref(col)))
    return out


def extract_datasources(doc: TwbDocument) -> tuple[list[Datasource], list[Parameter]]:
    datasources, parameters = [], []
    for ds in doc.root.findall("./datasources/datasource"):
        ds_id = ds.get("name")
        is_params = ds_id == "Parameters"
        connections: dict[str, Connection] = {}
        for nc in ds.findall("./connection/named-connections/named-connection"):
            c = nc.find("connection")
            ca = attrs(c) if c is not None else {}
            connections[nc.get("name")] = Connection(
                name=nc.get("name"), caption=nc.get("caption"), connection_class=ca.get("class"),
                directory=ca.get("directory"), filename=ca.get("filename"), attributes=ca,
                source=doc.ref(c if c is not None else nc))
        object_ids = {o.get("caption"): o.get("id") for o in ds.findall("./object-graph/objects/object")}
        tables = _tables(doc, ds, connections, object_ids)

        extract = None
        ex = ds.find("extract")
        if ex is not None:
            ec = ex.find("connection")
            extract = Extract(
                enabled=to_bool(ex.get("enabled")),
                connection_class=ec.get("class") if ec is not None else None,
                dbname=ec.get("dbname") if ec is not None else None,
                update_time=ec.get("update-time") if ec is not None else None,
                tables=[r.get("name") for r in ec.iter("relation") if r.get("type") == "table"] if ec is not None else [],
                available=False, source=doc.ref(ex))

        calcs = [_calculation(doc, c, ds_id) for c in ds.findall("column") if c.find("calculation") is not None
                 and c.get("param-domain-type") is None]
        params = _parameters(doc, ds) if is_params else []
        parameters.extend(params)

        groups = [ActionGroup(name=g.get("name"), caption=g.get("caption"),
                              level=(g.find(".//groupfilter[@level]").get("level")
                                     if g.find(".//groupfilter[@level]") is not None else None),
                              attributes=attrs(g), source=doc.ref(g))
                  for g in ds.findall("group")]

        joins, unions = _physical_joins(doc, ds)
        dopt = ds.find("date-options")
        datasources.append(Datasource(
            datasource_id=ds_id, caption=ds.get("caption"), is_parameters=is_params,
            connections=list(connections.values()), tables=tables,
            fields=[] if is_params else _fields(doc, ds, tables),
            calculations=calcs, relationships=_relationships(doc, ds), action_groups=groups,
            extract=extract, has_custom_sql=bool(ds.xpath(".//relation[@type='text']")),
            physical_joins=joins, unions=unions,
            start_of_week=dopt.get("start-of-week") if dopt is not None else None,
            attributes=attrs(ds), source=doc.ref(ds)))

    # Link parameters to calculations that use them
    for p in parameters:
        for ds in datasources:
            for c in ds.calculations:
                if p.parameter_id in c.references_parameters:
                    p.used_by_calculations.append(f"[{ds.datasource_id}].{c.field}")
    return datasources, parameters


def find_parameter(parameters: list[Parameter], ref: str) -> Optional[Parameter]:
    return next((p for p in parameters if p.parameter_id == ref), None)
