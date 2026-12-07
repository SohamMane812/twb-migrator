"""Tableau calculation -> SQLGlot expression translation (modular).

``TRANSLATORS`` maps a Phase 1 calculation class to a translator function:

* ``tableau``         - formula language, via ``tableau_expr`` AST
* ``categorical-bin`` - Tableau groups (exact member matching)

Add a translator for a new class by registering a function with the same
signature. Function support is a whitelist (``FUNCTIONS``); table calculations,
LOD expressions and unknown functions raise ``Unsupported`` with a reason -
they are never approximated.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from sqlglot import exp

from .symbols import Symbol, SymbolTable, sql_type
from .tableau_expr import (
    BinOp, Call, Case, InList, Lit, Node, ParseError, Ref, Unary, UnsupportedSyntax, parse_formula,
)


class Unsupported(Exception):
    pass


@dataclass
class Typed:
    expr: exp.Expression
    is_aggregate: bool
    datatype: Optional[str]  # Tableau datatype of the result
    is_literal: bool = False


@dataclass
class Translation:
    status: str  # translated | unsupported
    translator: str
    expr: Optional[exp.Expression] = None
    is_aggregate: bool = False
    datatype: Optional[str] = None
    references: list[str] = field(default_factory=list)
    parameters: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reason: Optional[str] = None


class ExprContext:
    """What the translator needs from the planner: column and parameter expressions."""

    def __init__(self, symbols: SymbolTable, datasource: str,
                 column: Callable[[Symbol], exp.Expression],
                 parameter: Callable[[Symbol], tuple[exp.Expression, str]]):
        self.symbols, self.datasource = symbols, datasource
        self.column, self.parameter = column, parameter


# --------------------------------------------------------------------------
def _lit(v) -> exp.Expression:
    if v is None:
        return exp.Null()
    if isinstance(v, bool):
        return exp.Boolean(this=v)
    if isinstance(v, (int, float)):
        return exp.Literal.number(v)
    return exp.Literal.string(str(v))


def _cast(e: exp.Expression, t: str) -> exp.Expression:
    return exp.Cast(this=e, to=exp.DataType.build(t, dialect="duckdb"))


TABLE_CALCS = {
    "RANK", "RANK_DENSE", "RANK_MODIFIED", "RANK_PERCENTILE", "RANK_UNIQUE", "RUNNING_SUM", "RUNNING_AVG",
    "RUNNING_COUNT", "RUNNING_MIN", "RUNNING_MAX", "WINDOW_SUM", "WINDOW_AVG", "WINDOW_MIN", "WINDOW_MAX",
    "WINDOW_COUNT", "WINDOW_MEDIAN", "WINDOW_STDEV", "WINDOW_STDEVP", "WINDOW_VAR", "WINDOW_VARP",
    "WINDOW_PERCENTILE", "WINDOW_CORR", "WINDOW_COVAR", "LOOKUP", "PREVIOUS_VALUE", "INDEX", "FIRST", "LAST",
    "SIZE", "TOTAL",
}
_AGG = {"SUM": exp.Sum, "AVG": exp.Avg, "MEDIAN": exp.Median}


def _fn_agg(name):
    def f(args):
        if len(args) != 1:
            raise Unsupported(f"{name} expects 1 argument")
        (a,) = args
        if a.is_aggregate:
            raise Unsupported(f"nested aggregate {name}(aggregate)")
        dt = "real" if name in ("AVG", "MEDIAN") else a.datatype
        return Typed(_AGG[name](this=a.expr), True, dt)
    return f


def _fn_minmax(name):
    def f(args):
        if len(args) == 1:
            if args[0].is_aggregate:
                raise Unsupported(f"nested aggregate {name}(aggregate)")
            cls = exp.Min if name == "MIN" else exp.Max
            return Typed(cls(this=args[0].expr), True, args[0].datatype)
        if len(args) == 2:
            a, b = args
            if a.is_aggregate != b.is_aggregate:
                raise Unsupported("mixes aggregate and non-aggregate arguments")
            # Tableau MIN(a,b)/MAX(a,b) return NULL if either is NULL; LEAST/GREATEST skip NULLs.
            fn = exp.Least if name == "MIN" else exp.Greatest
            e = exp.Case(ifs=[exp.If(this=exp.or_(exp.Is(this=a.expr, expression=exp.Null()),
                                                  exp.Is(this=b.expr, expression=exp.Null())),
                                     true=exp.Null())],
                         default=fn(this=a.expr, expressions=[b.expr]))
            return Typed(e, a.is_aggregate, a.datatype)
        raise Unsupported(f"{name} expects 1 or 2 arguments")
    return f


def _fn_count(distinct):
    def f(args):
        if len(args) != 1 or args[0].is_aggregate:
            raise Unsupported("COUNT/COUNTD expect one non-aggregate argument")
        inner = exp.Distinct(expressions=[args[0].expr]) if distinct else args[0].expr
        return Typed(exp.Count(this=inner), True, "integer")
    return f


def _unary(fn, dt=None, n=1):
    def f(args):
        if len(args) != n:
            raise Unsupported(f"expects {n} argument(s)")
        return Typed(fn(*[a.expr for a in args]), any(a.is_aggregate for a in args), dt or args[0].datatype)
    return f


def _round(args):
    if len(args) not in (1, 2):
        raise Unsupported("ROUND expects 1 or 2 arguments")
    return Typed(exp.Round(this=args[0].expr, decimals=args[1].expr if len(args) == 2 else None),
                 args[0].is_aggregate, "real")


FUNCTIONS: dict[str, Callable[[list[Typed]], Typed]] = {
    "SUM": _fn_agg("SUM"), "AVG": _fn_agg("AVG"), "MEDIAN": _fn_agg("MEDIAN"),
    "MIN": _fn_minmax("MIN"), "MAX": _fn_minmax("MAX"),
    "COUNT": _fn_count(False), "COUNTD": _fn_count(True),
    "ZN": _unary(lambda a: exp.Coalesce(this=a, expressions=[exp.Literal.number(0)])),
    "IFNULL": _unary(lambda a, b: exp.Coalesce(this=a, expressions=[b]), n=2),
    "ISNULL": _unary(lambda a: exp.Is(this=a, expression=exp.Null()), "boolean"),
    "ABS": _unary(lambda a: exp.Abs(this=a)),
    "ROUND": _round,
    "UPPER": _unary(lambda a: exp.Upper(this=a), "string"),
    "LOWER": _unary(lambda a: exp.Lower(this=a), "string"),
    "LEN": _unary(lambda a: exp.Length(this=a), "integer"),
    "TRIM": _unary(lambda a: exp.Trim(this=a), "string"),
    "FLOAT": _unary(lambda a: _cast(a, "DOUBLE"), "real"),
}


# --------------------------------------------------------------------------
class CalcTranslator:
    def __init__(self, ctx: ExprContext):
        self.ctx = ctx
        self._cache: dict[str, Translation] = {}
        self._stack: list[str] = []

    # ---- public ------------------------------------------------------
    def field(self, sym: Symbol) -> Typed:
        """Expression for any symbol: physical column, parameter, calculation or group."""
        if sym.kind == "physical":
            return Typed(self.ctx.column(sym), False, sym.datatype)
        if sym.kind == "parameter":
            e, _ = self.ctx.parameter(sym)
            return Typed(e, False, sym.datatype, is_literal=True)
        if sym.kind in ("calculation", "group"):
            t = self.translate(sym)
            if t.status != "translated":
                raise Unsupported(f"depends on unsupported calculation {sym.caption}: {t.reason}")
            return Typed(exp.Paren(this=t.expr.copy()), t.is_aggregate, t.datatype)
        raise Unsupported(f"field {sym.key} of kind {sym.kind!r} cannot be used in an expression")

    def translate(self, sym: Symbol) -> Translation:
        if sym.key in self._cache:
            return self._cache[sym.key]
        calc = sym.calculation
        cls = calc.calc_class if calc else None
        fn = TRANSLATORS.get(cls or "")
        if fn is None:
            t = Translation(status="unsupported", translator=str(cls), reason=f"no translator for calculation class {cls!r}")
        elif sym.key in self._stack:
            t = Translation(status="unsupported", translator=cls, reason="circular calculation reference")
        else:
            self._stack.append(sym.key)
            try:
                t = fn(self, sym)
            except (Unsupported, UnsupportedSyntax) as e:
                t = Translation(status="unsupported", translator=cls, reason=str(e))
            except ParseError as e:
                t = Translation(status="unsupported", translator=cls, reason=f"formula parse error: {e}")
            finally:
                self._stack.pop()
        self._cache[sym.key] = t
        return t

    # ---- formula AST -> SQL --------------------------------------------
    def node(self, n: Node, refs: list[str], params: list[str]) -> Typed:
        if isinstance(n, Lit):
            if n.type in ("date", "datetime"):
                m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}:\d{2}))?", n.value)
                if not m:
                    raise Unsupported(f"date literal #{n.value}# is not ISO formatted")
                if n.type == "date" or m.group(2) is None:
                    return Typed(_cast(exp.Literal.string(m.group(1)), "DATE"), False, "date", True)
                return Typed(_cast(exp.Literal.string(f"{m.group(1)} {m.group(2)}"), "TIMESTAMP"), False,
                             "datetime", True)
            return Typed(_lit(n.value), False, None if n.type == "null" else n.type, True)
        if isinstance(n, Ref):
            sym = self.ctx.symbols.resolve_formula_ref(self.ctx.datasource, n.raw)
            if sym is None:
                raise Unsupported(f"unresolved field reference {n.raw}")
            if sym.key not in refs:
                refs.append(sym.key)
            if sym.kind == "parameter":
                _, name = self.ctx.parameter(sym)
                if name not in params:
                    params.append(name)
            elif sym.kind in ("calculation", "group"):
                inner = self.translate(sym)
                for p in inner.parameters:
                    if p not in params:
                        params.append(p)
            return self.field(sym)
        if isinstance(n, Call):
            if n.name in TABLE_CALCS:
                raise Unsupported(f"table calculation {n.name}() depends on Tableau partitioning/addressing")
            fn = FUNCTIONS.get(n.name)
            if fn is None:
                raise Unsupported(f"function {n.name}() is not in the translator registry")
            return fn([self.node(a, refs, params) for a in n.args])
        if isinstance(n, Unary):
            o = self.node(n.operand, refs, params)
            e = exp.Not(this=o.expr) if n.op == "NOT" else exp.Neg(this=o.expr)
            return Typed(e, o.is_aggregate, "boolean" if n.op == "NOT" else o.datatype)
        if isinstance(n, InList):
            o = self.node(n.operand, refs, params)
            items = [self.node(i, refs, params) for i in n.items]
            self._check_mix([o, *items])
            return Typed(exp.In(this=o.expr, expressions=[i.expr for i in items]), o.is_aggregate, "boolean")
        if isinstance(n, BinOp):
            a, b = self.node(n.left, refs, params), self.node(n.right, refs, params)
            self._check_mix([a, b])
            agg = a.is_aggregate or b.is_aggregate
            op = n.op
            if op == "AND":
                return Typed(exp.And(this=a.expr, expression=b.expr), agg, "boolean")
            if op == "OR":
                return Typed(exp.Or(this=a.expr, expression=b.expr), agg, "boolean")
            cmp = {"=": exp.EQ, "!=": exp.NEQ, "<": exp.LT, "<=": exp.LTE, ">": exp.GT, ">=": exp.GTE}
            if op in cmp:
                return Typed(cmp[op](this=a.expr, expression=b.expr), agg, "boolean")
            if op == "+" and "string" in (a.datatype, b.datatype):
                return Typed(exp.DPipe(this=a.expr, expression=b.expr, safe=True), agg, "string")
            if op == "/":
                # Tableau: real division; x/0 -> NULL
                e = exp.Div(this=_cast(a.expr, "DOUBLE"),
                            expression=exp.Nullif(this=b.expr, expression=exp.Literal.number(0)))
                return Typed(e, agg, "real")
            cls = {"+": exp.Add, "-": exp.Sub, "*": exp.Mul, "%": exp.Mod}[op]
            dt = "real" if "real" in (a.datatype, b.datatype) else (a.datatype or b.datatype)
            return Typed(cls(this=a.expr, expression=b.expr), agg, dt)
        if isinstance(n, Case):
            subj = self.node(n.subject, refs, params) if n.subject is not None else None
            parts = [subj] if subj else []
            ifs, results = [], []
            for w, r in n.whens:
                wt, rt = self.node(w, refs, params), self.node(r, refs, params)
                parts += [wt, rt]
                results.append(rt)
                ifs.append(exp.If(this=wt.expr, true=rt.expr))
            default = self.node(n.default, refs, params) if n.default is not None else None
            if default:
                parts.append(default)
                results.append(default)
            self._check_mix(parts)
            dt = next((r.datatype for r in results if r.datatype), None)
            if {r.datatype for r in results if r.datatype} - {dt} - ({"integer", "real"} if dt in ("integer", "real") else set()):
                raise Unsupported("CASE/IF branches return different data types")
            return Typed(exp.Case(this=subj.expr if subj else None, ifs=ifs, default=default.expr if default else None),
                         any(p.is_aggregate for p in parts), dt)
        raise Unsupported(f"unsupported expression node {type(n).__name__}")

    @staticmethod
    def _check_mix(parts: list[Typed]) -> None:
        non_lit = [p for p in parts if not p.is_literal]
        if non_lit and len({p.is_aggregate for p in non_lit}) > 1:
            raise Unsupported("expression mixes aggregate and non-aggregate arguments")


# --------------------------------------------------------------------------
# Translators by calculation class
# --------------------------------------------------------------------------
def translate_formula(tr: CalcTranslator, sym: Symbol) -> Translation:
    calc = sym.calculation
    if not calc.formula:
        raise Unsupported("calculation has no formula")
    refs: list[str] = []
    params: list[str] = []
    t = tr.node(parse_formula(calc.formula), refs, params)
    notes = []
    if any(isinstance(x, exp.Case) for x in t.expr.walk()):
        notes.append("CASE/IF: a NULL condition falls through to ELSE, as in SQL.")
    if params:
        notes.append("Parameter values are bound at runtime and validated against the parameter's domain.")
    return Translation(status="translated", translator="tableau", expr=t.expr, is_aggregate=t.is_aggregate,
                       datatype=sym.datatype or t.datatype, references=refs, parameters=params, notes=notes)


def translate_bin(tr: CalcTranslator, sym: Symbol) -> Translation:
    calc = sym.calculation
    base = tr.ctx.symbols.resolve_formula_ref(tr.ctx.datasource, calc.base_column or "")
    if base is None:
        raise Unsupported(f"group base column {calc.base_column} not resolved")
    b = tr.field(base)
    if b.is_aggregate:
        raise Unsupported("group over an aggregate")
    if base.datatype != "string":
        raise Unsupported(f"group on a {base.datatype} field (only string groups are translated)")
    ifs = []
    for bin_ in calc.bins:
        if not bin_.members:
            continue
        lits = []
        for raw, m in zip(bin_.members_raw, bin_.members):
            if raw.startswith('"'):
                lits.append(exp.Literal.string(m))  # exact code points (NBSP, case) preserved
            elif re.fullmatch(r"-?\d+(\.\d+)?", raw.strip()):
                lits.append(exp.Literal.number(raw.strip()))
            else:
                raise Unsupported(f"group member literal {raw!r} not understood")
        ifs.append(exp.If(this=exp.In(this=b.expr.copy(), expressions=lits), true=exp.Literal.string(bin_.value)))
    notes = ["Group members are matched exactly (case- and whitespace-sensitive, no normalization); values in "
             "no group keep their own value, NULL stays NULL."]
    if base.collation:
        notes.append(f"Tableau collation on {base.caption}: {base.collation}; its case/whitespace semantics are not "
                     "documented in the TWB schema, so exact matching is unverified against Tableau.")
    e = exp.Case(ifs=ifs, default=b.expr.copy()) if ifs else b.expr.copy()
    return Translation(status="translated", translator="categorical-bin", expr=e, datatype="string",
                       references=[base.key], notes=notes)


TRANSLATORS: dict[str, Callable[[CalcTranslator, Symbol], Translation]] = {
    "tableau": translate_formula,
    "categorical-bin": translate_bin,
}


def sql_type_of(datatype: Optional[str]) -> Optional[str]:
    return sql_type(datatype)
