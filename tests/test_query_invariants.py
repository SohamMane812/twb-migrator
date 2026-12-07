"""Phase 3 workbook-agnostic invariants (BA + synthetic query fixtures)."""
import json
import re

import jsonschema
import pytest
import sqlglot

from compiler.build import OUTPUT_FILES, write_query_outputs
from compiler.export_schemas import SCHEMAS, render
from compiler.query_schema import CONFIDENCE_LEVELS, QueryDiagnostics, QueryDocument, QueryMapping, SqlDocument

from .conftest import QUERY_TWBS, SCHEMA_DIR, build_queries_for


@pytest.fixture(params=QUERY_TWBS, ids=lambda p: p.name, scope="module")
def case(request):
    return build_queries_for(request.param)


def test_one_query_per_worksheet_unique_ids(case):
    wb, _, _, qdoc, sdoc, _, _ = case
    assert [q.worksheet_name for q in qdoc.queries] == [w.name for w in wb.worksheets]
    ids = [q.query_id for q in qdoc.queries]
    assert len(ids) == len(set(ids))
    assert {s.query_id for s in sdoc.queries} == set(ids)


def test_placeholders_match_parameter_specs(case):
    _, _, _, qdoc, sdoc, _, _ = case
    registry = {p.name for p in sdoc.parameters}
    for s in sdoc.queries:
        q = next(x for x in qdoc.queries if x.query_id == s.query_id)
        if s.sql is None:
            assert q.validation.status == "unsupported" and q.sql_id is None
            continue
        used = set(re.findall(r"\$([a-z0-9_]+)", s.sql))
        assert used == set(q.runtime_parameters) == {p.name for p in s.parameters}
        assert used <= registry
        assert set(s.default_bindings) == used


def test_runtime_values_are_never_inlined(case):
    _, _, _, qdoc, sdoc, _, _ = case
    for s in sdoc.queries:
        if not s.sql:
            continue
        for p in s.parameters:
            if p.kind in ("range_min", "range_max") and p.default is not None:
                assert str(p.default) not in s.sql  # saved filter bounds live in bindings, not SQL text
        assert s.display_sql_with_defaults != s.sql or not s.parameters


def test_sql_parses_and_is_stable(case):
    _, _, _, _, sdoc, _, _ = case
    for s in sdoc.queries:
        if s.sql:
            again = sqlglot.parse_one(s.sql, read="duckdb").sql(dialect="duckdb", pretty=True)
            assert again == s.sql
            sqlglot.parse_one(s.display_sql_with_defaults, read="duckdb")


def test_confidence_levels_are_monotonic(case):
    _, _, _, qdoc, _, _, _ = case
    for q in qdoc.queries:
        flags = [getattr(q.validation, k) for k in CONFIDENCE_LEVELS]
        assert flags == sorted(flags, reverse=True), (q.worksheet_name, flags)  # no level without the one below
        assert q.validation.highest_level == CONFIDENCE_LEVELS[sum(flags) - 1]
        assert q.validation.results_validated_against_tableau is False


def test_output_schema_matches_select_list(case):
    _, _, _, qdoc, sdoc, _, _ = case
    for q in qdoc.queries:
        names = [c.name for c in q.output_schema]
        assert names == [d.output_name for d in q.dimensions] + [m.output_name for m in q.measures]
        if q.validation.sql_schema_bound:
            assert [c for c, _ in q.validation.details["schema_bind"]["columns"]] == names
            assert all(c.sql_type for c in q.output_schema)


def test_source_refs_resolve(case):
    _, doc, _, qdoc, _, _, diags = case

    def refs(o):
        if isinstance(o, dict):
            if set(o) == {"xpath", "line"}:
                yield o
            for v in o.values():
                yield from refs(v)
        elif isinstance(o, list):
            for v in o:
                yield from refs(v)

    found = 0
    for model in (qdoc, diags):
        for r in refs(model.model_dump(mode="json")):
            (el,) = doc.resolve(r["xpath"])
            assert el.sourceline == r["line"]
            found += 1
    assert found


def test_layout_and_chart_config_stay_out_of_queries(case):
    _, _, _, qdoc, _, _, _ = case
    text = json.dumps(qdoc.model_dump(mode="json"))
    for key in ('"pixels"', '"geometry"', '"mark_class"', '"encodings"', '"box"'):
        assert key not in text


def test_outputs_validate_and_round_trip(case, tmp_path):
    _, _, _, qdoc, sdoc, mapping, diags = case
    write_query_outputs(qdoc, sdoc, mapping, diags, tmp_path)
    for out_name, schema_name in zip(OUTPUT_FILES, SCHEMAS):
        data = json.loads((tmp_path / out_name).read_text(encoding="utf-8"))
        jsonschema.validate(data, json.loads((SCHEMA_DIR / schema_name).read_text(encoding="utf-8")))
    assert QueryDocument.model_validate_json((tmp_path / "query_objects.json").read_text(encoding="utf-8")) == qdoc
    assert SqlDocument.model_validate_json((tmp_path / "sql_queries.json").read_text(encoding="utf-8")) == sdoc
    assert QueryMapping.model_validate_json((tmp_path / "query_mapping.json").read_text(encoding="utf-8")) == mapping
    assert QueryDiagnostics.model_validate_json((tmp_path / "query_diagnostics.json").read_text(encoding="utf-8")) == diags
    assert (tmp_path / "query_report.md").read_text(encoding="utf-8").startswith("# Phase 3 query report")


def test_deterministic(case, tmp_path):
    wb, doc, _, qdoc, sdoc, mapping, diags = case
    h1 = write_query_outputs(qdoc, sdoc, mapping, diags, tmp_path / "a")
    again = build_queries_for(doc.path)
    h2 = write_query_outputs(*again[3:], tmp_path / "b")
    assert h1 == h2


def test_compiler_reads_phase1_json_only(case, tmp_path):
    """Built from the serialized Phase 1/2 JSON, the result equals the in-memory build."""
    from extractor.layout_schema import LayoutDocument
    from extractor.schema import Workbook
    from compiler.build import build_queries
    wb, _, layout, qdoc, sdoc, _, _ = case
    wb2 = Workbook.model_validate_json(wb.model_dump_json())
    lay2 = LayoutDocument.model_validate_json(layout.model_dump_json())
    q2, s2, _, _ = build_queries(wb2, lay2)
    assert q2 == qdoc and s2 == sdoc


def test_committed_query_schemas_are_current():
    for name, text in render().items():
        assert (SCHEMA_DIR / name).read_text(encoding="utf-8") == text, f"run python -m compiler.export_schemas"
