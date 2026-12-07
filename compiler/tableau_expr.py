"""Tableau calculation language: tokenizer + recursive-descent parser -> AST.

Covers the row-level and aggregate subset used by typical workbooks:
literals, field and parameter references, + - * / %, comparisons, AND/OR/NOT,
IN (...), CASE ... WHEN ... THEN ... [ELSE ...] END, IF/ELSEIF/ELSE/END and
function calls. Level-of-detail expressions ({FIXED ...}) are recognised and
raised as unsupported rather than mis-parsed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional, Union


class ParseError(ValueError):
    pass


class UnsupportedSyntax(ValueError):
    pass


# --------------------------------------------------------------------------
# AST
# --------------------------------------------------------------------------
@dataclass
class Lit:
    value: object
    type: str  # string | integer | real | boolean | null | date | datetime


@dataclass
class Ref:
    raw: str  # e.g. "[rating]" or "[Parameters].[Parameter 1]"


@dataclass
class Call:
    name: str  # upper-cased
    args: list["Node"]


@dataclass
class BinOp:
    op: str  # + - * / % = != < <= > >= AND OR
    left: "Node"
    right: "Node"


@dataclass
class Unary:
    op: str  # NOT | -
    operand: "Node"


@dataclass
class InList:
    operand: "Node"
    items: list["Node"]


@dataclass
class Case:
    subject: Optional["Node"]  # None for IF-style searched case
    whens: list[tuple["Node", "Node"]] = field(default_factory=list)
    default: Optional["Node"] = None


Node = Union[Lit, Ref, Call, BinOp, Unary, InList, Case]

# --------------------------------------------------------------------------
# Tokenizer
# --------------------------------------------------------------------------
KEYWORDS = {"CASE", "WHEN", "THEN", "ELSE", "ELSEIF", "END", "IF", "AND", "OR", "NOT", "IN",
            "TRUE", "FALSE", "NULL"}
_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>//[^\n]*|/\*.*?\*/)
  | (?P<ref>\[(?:[^\]]|\]\])*\](?:\.\[(?:[^\]]|\]\])*\])*)
  | (?P<str>'(?:[^']|'')*'|"(?:[^"]|"")*")
  | (?P<date>\#[^#]*\#)
  | (?P<num>\d+\.\d*|\.\d+|\d+)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op><=|>=|==|!=|<>|[-+*/%=<>(),{}:^])
""", re.VERBOSE | re.DOTALL)


@dataclass
class Tok:
    kind: str
    value: str
    pos: int


def tokenize(text: str) -> list[Tok]:
    out, pos = [], 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise ParseError(f"unexpected character {text[pos]!r} at {pos}")
        kind = m.lastgroup
        if kind not in ("ws", "comment"):
            v = m.group(kind)
            if kind == "ident" and v.upper() in KEYWORDS:
                out.append(Tok("kw", v.upper(), pos))
            else:
                out.append(Tok(kind, v, pos))
        pos = m.end()
    out.append(Tok("eof", "", pos))
    return out


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------
class _Parser:
    def __init__(self, text: str):
        self.toks = tokenize(text)
        self.i = 0

    def peek(self, k=0) -> Tok:
        return self.toks[self.i + k]

    def next(self) -> Tok:
        t = self.toks[self.i]
        self.i += 1
        return t

    def accept(self, kind, value=None) -> Optional[Tok]:
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            return self.next()
        return None

    def expect(self, kind, value=None) -> Tok:
        t = self.accept(kind, value)
        if t is None:
            got = self.peek()
            raise ParseError(f"expected {value or kind} at {got.pos}, got {got.value or got.kind!r}")
        return t

    def parse(self) -> Node:
        node = self.expr()
        if self.peek().kind != "eof":
            raise ParseError(f"unexpected {self.peek().value!r} at {self.peek().pos}")
        return node

    def expr(self) -> Node:
        return self.or_()

    def or_(self):
        n = self.and_()
        while self.accept("kw", "OR"):
            n = BinOp("OR", n, self.and_())
        return n

    def and_(self):
        n = self.not_()
        while self.accept("kw", "AND"):
            n = BinOp("AND", n, self.not_())
        return n

    def not_(self):
        if self.accept("kw", "NOT"):
            return Unary("NOT", self.not_())
        return self.cmp()

    def cmp(self):
        n = self.add()
        t = self.peek()
        if t.kind == "op" and t.value in ("=", "==", "!=", "<>", "<", "<=", ">", ">="):
            self.next()
            op = {"==": "=", "<>": "!="}.get(t.value, t.value)
            return BinOp(op, n, self.add())
        if self.accept("kw", "IN"):
            self.expect("op", "(")
            items = [self.expr()]
            while self.accept("op", ","):
                items.append(self.expr())
            self.expect("op", ")")
            return InList(n, items)
        return n

    def add(self):
        n = self.mul()
        while self.peek().kind == "op" and self.peek().value in ("+", "-"):
            n = BinOp(self.next().value, n, self.mul())
        return n

    def mul(self):
        n = self.unary()
        while self.peek().kind == "op" and self.peek().value in ("*", "/", "%"):
            n = BinOp(self.next().value, n, self.unary())
        return n

    def unary(self):
        if self.accept("op", "-"):
            return Unary("-", self.unary())
        if self.accept("op", "+"):
            return self.unary()
        n = self.primary()
        if self.peek().kind == "op" and self.peek().value == "^":
            raise UnsupportedSyntax("power operator ^")
        return n

    def primary(self) -> Node:
        t = self.peek()
        if t.kind == "op" and t.value == "{":
            raise UnsupportedSyntax("level-of-detail expression { ... }")
        if t.kind == "op" and t.value == "(":
            self.next()
            n = self.expr()
            self.expect("op", ")")
            return n
        if t.kind == "ref":
            return Ref(self.next().value)
        if t.kind == "str":
            s = self.next().value
            q = s[0]
            return Lit(s[1:-1].replace(q + q, q), "string")
        if t.kind == "num":
            v = self.next().value
            return Lit(float(v), "real") if "." in v else Lit(int(v), "integer")
        if t.kind == "date":
            v = self.next().value[1:-1].strip()
            return Lit(v, "datetime" if ":" in v else "date")
        if t.kind == "kw":
            if t.value in ("TRUE", "FALSE"):
                self.next()
                return Lit(t.value == "TRUE", "boolean")
            if t.value == "NULL":
                self.next()
                return Lit(None, "null")
            if t.value == "CASE":
                return self.case()
            if t.value == "IF":
                return self.if_()
        if t.kind == "ident":
            name = self.next().value.upper()
            self.expect("op", "(")
            args = []
            if not self.accept("op", ")"):
                args.append(self.expr())
                while self.accept("op", ","):
                    args.append(self.expr())
                self.expect("op", ")")
            return Call(name, args)
        raise ParseError(f"unexpected {t.value or t.kind!r} at {t.pos}")

    def case(self) -> Case:
        self.expect("kw", "CASE")
        c = Case(subject=self.expr())
        while self.accept("kw", "WHEN"):
            w = self.expr()
            self.expect("kw", "THEN")
            c.whens.append((w, self.expr()))
        if not c.whens:
            raise ParseError("CASE without WHEN")
        if self.accept("kw", "ELSE"):
            c.default = self.expr()
        self.expect("kw", "END")
        return c

    def if_(self) -> Case:
        self.expect("kw", "IF")
        c = Case(subject=None)
        cond = self.expr()
        self.expect("kw", "THEN")
        c.whens.append((cond, self.expr()))
        while self.accept("kw", "ELSEIF"):
            cond = self.expr()
            self.expect("kw", "THEN")
            c.whens.append((cond, self.expr()))
        if self.accept("kw", "ELSE"):
            c.default = self.expr()
        self.expect("kw", "END")
        return c


def parse_formula(text: str) -> Node:
    return _Parser(text).parse()
