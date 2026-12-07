"""Workbook-agnostic invariants. Run against every TWB fixture."""
import json

import pytest

from extractor import build_workbook, load_twb, write_outputs
from extractor.parse_workbook import TwbError, split_brackets, parse_field_ref, parse_shelf_expression
from extractor.schema import Workbook

from .conftest import ALL_TWBS


def _source_refs(obj, path="$"):
    if isinstance(obj, dict):
        if set(obj) == {"xpath", "line"}:
            yield path, obj
        for k, v in obj.items():
            yield from _source_refs(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _source_refs(v, f"{path}[{i}]")


@pytest.fixture(params=ALL_TWBS, ids=lambda p: p.name)
def case(request):
    return build_workbook(request.param), load_twb(request.param)


def test_every_source_ref_resolves_to_one_element(case):
    wb, doc = case
    refs = list(_source_refs(wb.model_dump(mode="json")))
    assert refs, "IR should carry source references"
    for where, ref in refs:
        els = doc.resolve(ref["xpath"])
        assert len(els) == 1, f"{where}: {ref['xpath']} resolved to {len(els)} elements"
        assert els[0].sourceline == ref["line"], where


def test_zone_tree_is_consistent(case):
    wb, doc = case
    for d in wb.dashboards:
        xml_count = len(doc.resolve(f"{d.source.xpath}/zones//zone"))
        assert len(d.zones) == xml_count
        reached, stack = set(), list(d.root_zone_ids)
        while stack:
            zid = stack.pop()
            reached.add(zid)
            for c in d.zones[zid].children:
                assert d.zones[c].parent_id == zid
                assert d.zones[c].depth == d.zones[zid].depth + 1
                stack.append(c)
        assert reached == set(d.zones)
        for z in d.zones.values():
            el = doc.resolve(z.source.xpath)[0]
            assert el.tag == "zone" and el.get("id") == z.zone_id


# Geometry derivation (fractions/pixels) and child-in-parent bounds checks belong to
# Phase 2 (layout normalization) and will be added with that module.


def test_sheet_zones_reference_real_worksheets_or_are_reported(case):
    wb, _ = case
    names = {w.name for w in wb.worksheets}
    reported = {u.subject for u in wb.unsupported}
    for d in wb.dashboards:
        for z in d.zones.values():
            if z.kind == "worksheet":
                assert z.worksheet in names or f"zone:{z.zone_id}" in reported


def test_output_is_deterministic_and_round_trips(case, tmp_path):
    wb, doc = case
    h1 = write_outputs(wb, tmp_path / "a")
    h2 = write_outputs(build_workbook(doc.path), tmp_path / "b")
    assert h1 == h2
    restored = Workbook.model_validate(json.loads((tmp_path / "a" / "workbook.json").read_text(encoding="utf-8")))
    assert restored == wb


# --------------------------------------------------------------------------
def test_parser_refuses_external_entities(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET", encoding="utf-8")
    evil = tmp_path / "evil.twb"
    evil.write_text(f"""<?xml version="1.0"?>
<!DOCTYPE workbook [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>
<workbook version="18.1"><preferences>&xxe;</preferences></workbook>""", encoding="utf-8")
    doc = load_twb(evil)
    from lxml import etree
    assert b"TOP-SECRET" not in etree.tostring(doc.root)


def test_rejects_non_workbook_and_twbx(tmp_path):
    p = tmp_path / "x.twb"
    p.write_text("<notaworkbook/>", encoding="utf-8")
    with pytest.raises(TwbError):
        load_twb(p)
    z = tmp_path / "x.twbx"
    z.write_bytes(b"PK\x03\x04rest")
    with pytest.raises(TwbError):
        load_twb(z)


def test_field_ref_parsing():
    r = parse_field_ref("[federated.x].[avg:Calculation_1:qk]")
    assert (r.datasource, r.field, r.derivation, r.role_type) == ("federated.x", "Calculation_1", "Avg", "quantitative")
    t = parse_field_ref("[federated.x].[__tableau_internal_object_id__].[cnt:orders.csv_ABC:qk]")
    assert t.is_table_object and t.derivation == "Count" and t.field == "orders.csv_ABC"
    assert parse_field_ref("[ds].[:Measure Names]").special == "measure_names"
    assert parse_field_ref("[ds].[Latitude (generated)]").special == "generated_geo"
    assert parse_field_ref("[ds].[Action (Place)]").special == "action_group"
    assert split_brackets("[a]]b].[c]") == ["a]b", "c"]
    fields, ops = parse_shelf_expression("([d].[avg:m1:qk] + [d].[sum:m2:qk])")
    assert [f.field for f in fields] == ["m1", "m2"] and ops == ["+"]
