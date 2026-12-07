"""Calculation translator units: parser, function registry, unsupported detection."""
import pytest
from sqlglot import exp

from compiler.calc_translator import TRANSLATORS, CalcTranslator, ExprContext, Translation
from compiler.symbols import Symbol, SymbolTable
from compiler.tableau_expr import Call, Case, Lit, ParseError, Ref, UnsupportedSyntax, parse_formula
from extractor import build_workbook
from extractor.schema import Calculation, SourceRef

from .conftest import SYN_SALES

DS = "federated.syn5"


@pytest.fixture(scope="module")
def tr():
    st = SymbolTable(build_workbook(SYN_SALES))
    ctx = ExprContext(st, DS,
                      lambda s: exp.column(s.column, table=st.table(DS, s.table_object_id).sql_name, quoted=True),
                      lambda s: (exp.Placeholder(this="p_" + s.name.replace(" ", "_").lower()),
                                 "p_" + s.name.replace(" ", "_").lower()))
    return CalcTranslator(ctx)


def _calc(tr, formula, cls="tableau"):
    c = Calculation(field="[T]", datasource=DS, calc_class=cls, formula=formula, source=SourceRef(xpath="/t"))
    s = Symbol(key=f"[{DS}].[T_{abs(hash((formula, cls)))}]", name="T", caption="T", kind="calculation",
               datasource=DS, calculation=c)
    return tr.translate(s)


def test_parser_shapes():
    assert isinstance(parse_formula("CASE [p] WHEN 'a' THEN 1 ELSE 2 END"), Case)
    n = parse_formula("IF [x] > 1 THEN 'a' ELSEIF [x] > 0 THEN 'b' END")
    assert isinstance(n, Case) and n.subject is None and len(n.whens) == 2
    assert isinstance(parse_formula("sum([sales])"), Call)
    assert parse_formula("'it''s'") == Lit("it's", "string")
    assert parse_formula("[Parameters].[Parameter 1]") == Ref("[Parameters].[Parameter 1]")
    assert parse_formula("// comment\n 1") == Lit(1, "integer")
    with pytest.raises(UnsupportedSyntax):
        parse_formula("{FIXED [region] : SUM([sales])}")
    with pytest.raises(ParseError):
        parse_formula("CASE [x] END")


@pytest.mark.parametrize("formula,expected", [
    ("SUM([sales]) / COUNT([order_id])",
     'CAST(SUM("orders_csv"."sales") AS DOUBLE) / NULLIF(COUNT("orders_csv"."order_id"), 0)'),
    ("ZN([sales])", 'COALESCE("orders_csv"."sales", 0)'),
    ("[region] + ' / ' + [segment]", '"orders_csv"."region" || \' / \' || "orders_csv"."segment"'),
    ("[region] IN ('East', 'West')", '"orders_csv"."region" IN (\'East\', \'West\')'),
    ("IF [sales] >= 50 THEN 'big' ELSE 'small' END",
     "CASE WHEN \"orders_csv\".\"sales\" >= 50 THEN 'big' ELSE 'small' END"),
    ("[order_date] >= #2024-02-01#", "\"orders_csv\".\"order_date\" >= CAST('2024-02-01' AS DATE)"),
    ("COUNTD([region])", 'COUNT(DISTINCT "orders_csv"."region")'),
    ("NOT ISNULL([sales]) AND [quantity] > 1",
     'NOT "orders_csv"."sales" IS NULL AND "orders_csv"."quantity" > 1'),
])
def test_supported_translations(tr, formula, expected):
    t = _calc(tr, formula)
    assert t.status == "translated", t.reason
    assert t.expr.sql(dialect="duckdb") == expected


@pytest.mark.parametrize("formula,reason", [
    ("RANK(SUM([sales]))", "table calculation RANK()"),
    ("WINDOW_AVG(SUM([sales]))", "table calculation WINDOW_AVG()"),
    ("{FIXED [region] : SUM([sales])}", "level-of-detail"),
    ("SUM([sales]) + [quantity]", "mixes aggregate and non-aggregate"),
    ("SUM(AVG([sales]))", "nested aggregate"),
    ("REGEXP_EXTRACT([region], 'a')", "not in the translator registry"),
    ("[no_such_field] + 1", "unresolved field reference"),
    ("[order_date] = #01/02/2024#", "not ISO formatted"),
    ("IF [sales] > 1 THEN 'x' ELSE 2 END", "different data types"),
])
def test_unsupported_is_reported_not_approximated(tr, formula, reason):
    t = _calc(tr, formula)
    assert t.status == "unsupported" and t.expr is None
    assert reason in t.reason


def test_parameter_case_and_group(tr):
    st = tr.ctx.symbols
    picked = tr.translate(st.resolve(DS, "Calculation_picked"))
    assert picked.status == "translated" and picked.parameters == ["p_parameter_1"]
    group = tr.translate(st.resolve(DS, "Product (group)"))
    sql = group.expr.sql(dialect="duckdb")
    assert "'Widget B'" in sql and "'Widget B'" not in sql and sql.endswith('ELSE "orders_csv"."product" END')


def test_translator_registry_is_extensible(tr, monkeypatch):
    def upper_bin(t, sym):
        return Translation(status="translated", translator="shout", expr=exp.Literal.string("X"), datatype="string")
    monkeypatch.setitem(TRANSLATORS, "shout", upper_bin)
    t = _calc(tr, "ignored", cls="shout")
    assert t.status == "translated" and t.translator == "shout"
    assert _calc(tr, "x", cls="no-such-class").reason == "no translator for calculation class 'no-such-class'"
