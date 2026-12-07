"""Safe TWB loading and XML helpers shared by all extractors.

The parser disables entity resolution, DTD loading and network access so a
hostile workbook cannot read local files or reach the network.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from lxml import etree

from .schema import (
    FieldRef,
    FormattedRun,
    FormattedText,
    SourceRef,
    SourceFile,
    StyleBlock,
    StyleEncoding,
    StyleFormat,
)

USER_NS = "http://www.tableausoftware.com/xml/user"


class TwbError(ValueError):
    pass


@dataclass
class TwbDocument:
    path: Path
    tree: etree._ElementTree
    root: etree._Element
    sha256: str
    size: int

    def ref(self, el: etree._Element) -> SourceRef:
        return SourceRef(xpath=self.tree.getpath(el), line=el.sourceline)

    def resolve(self, xpath: str) -> list[etree._Element]:
        return self.tree.xpath(xpath)

    def source_file(self) -> SourceFile:
        r = self.root
        return SourceFile(
            file=self.path.name,
            sha256=self.sha256,
            bytes=self.size,
            tableau_version=r.get("version"),
            original_version=r.get("original-version"),
            source_build=r.get("source-build"),
            source_platform=r.get("source-platform"),
        )


def safe_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
        remove_blank_text=False,
    )


def load_twb(path: str | Path) -> TwbDocument:
    path = Path(path)
    data = path.read_bytes()
    if data[:2] == b"PK":
        raise TwbError(f"{path.name} looks like a .twbx (zip). Extract the inner .twb first.")
    tree = etree.ElementTree(etree.fromstring(data, parser=safe_parser()))
    root = tree.getroot()
    if root.tag != "workbook":
        raise TwbError(f"Expected Tableau <workbook> root, found <{root.tag}>")
    return TwbDocument(path=path, tree=tree, root=root,
                       sha256=hashlib.sha256(data).hexdigest(), size=len(data))


# --------------------------------------------------------------------------
# Attributes
# --------------------------------------------------------------------------
def attrs(el: etree._Element) -> dict[str, str]:
    """Element attributes with namespaced keys rendered as `user:name`."""
    out: dict[str, str] = {}
    for k, v in el.attrib.items():
        if k.startswith("{"):
            ns, local = k[1:].split("}", 1)
            prefix = "user" if ns == USER_NS else ns
            out[f"{prefix}:{local}"] = v
        else:
            out[k] = v
    return dict(sorted(out.items()))


def strip_quotes(value: Optional[str]) -> Optional[str]:
    """Tableau stores string literals as "value"; strip one pair of quotes only."""
    if value is None:
        return None
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def to_bool(value: Optional[str]) -> Optional[bool]:
    if value is None:
        return None
    return value.strip().lower() == "true"


# --------------------------------------------------------------------------
# Field references
# --------------------------------------------------------------------------
DERIVATIONS = {
    "none": "None", "avg": "Avg", "sum": "Sum", "cnt": "Count", "ctd": "CountD",
    "min": "Min", "max": "Max", "med": "Median", "attr": "Attribute", "usr": "User",
    "stdev": "Stdev", "var": "Var",
    "yr": "Year", "qr": "Quarter", "mn": "Month", "wk": "Week", "dy": "Day",
    "tyr": "Year-Trunc", "tqr": "Quarter-Trunc", "tmn": "Month-Trunc",
    "twk": "Week-Trunc", "tdy": "Day-Trunc",
}
TYPE_CODES = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}
_INSTANCE_RE = re.compile(r"^(?P<d>[a-z]+):(?P<f>.+):(?P<t>[a-z]{2})$")


def split_brackets(expr: str) -> list[str]:
    """Split `[a].[b c].[d]]e]` into ['a', 'b c', 'd]e'] (Tableau escapes ] as ]])."""
    parts: list[str] = []
    i, n = 0, len(expr)
    while i < n:
        if expr[i] == "[":
            j = i + 1
            buf = []
            while j < n:
                if expr[j] == "]":
                    if j + 1 < n and expr[j + 1] == "]":
                        buf.append("]")
                        j += 2
                        continue
                    break
                buf.append(expr[j])
                j += 1
            parts.append("".join(buf))
            i = j + 1
        elif expr[i] == ".":
            i += 1
        else:
            raise TwbError(f"Unexpected character {expr[i]!r} in field reference {expr!r}")
    return parts


def parse_field_ref(raw: str, default_datasource: Optional[str] = None) -> FieldRef:
    raw = raw.strip()
    parts = split_brackets(raw)
    if not parts:
        raise TwbError(f"Empty field reference: {raw!r}")
    is_table_object = "__tableau_internal_object_id__" in parts
    parts_wo = [p for p in parts if p != "__tableau_internal_object_id__"]
    if len(parts_wo) >= 2:
        datasource, instance = parts_wo[0], parts_wo[-1]
    else:
        datasource, instance = default_datasource, parts_wo[0]

    d_code = t_code = None
    field = instance
    m = _INSTANCE_RE.match(instance)
    if m and not instance.startswith(":"):
        d_code, field, t_code = m.group("d"), m.group("f"), m.group("t")

    special = None
    if instance == ":Measure Names":
        special = "measure_names"
    elif instance in ("Multiple Values", ":Measure Values"):
        special = "measure_values"
    elif instance.endswith("(generated)"):
        special = "generated_geo"
    elif instance.startswith("Action (") and instance.endswith(")"):
        special = "action_group"

    return FieldRef(
        raw=raw, datasource=datasource, instance=instance, field=field,
        derivation_code=d_code, derivation=DERIVATIONS.get(d_code) if d_code else None,
        type_code=t_code, role_type=TYPE_CODES.get(t_code) if t_code else None,
        is_table_object=is_table_object, special=special,
    )


_REF_TOKEN = re.compile(r"(?:\[(?:[^\]]|\]\])*\])(?:\.\[(?:[^\]]|\]\])*\])*")


def parse_shelf_expression(text: Optional[str]) -> tuple[list[FieldRef], list[str]]:
    """Tokenize a rows/cols shelf: field refs plus operators (+ / *)."""
    text = text or ""
    fields = [parse_field_ref(m.group(0)) for m in _REF_TOKEN.finditer(text)]
    remainder = _REF_TOKEN.sub(" ", text)
    ops = [c for c in remainder if c in "+/*"]
    return fields, ops


def field_refs_in_text(text: str) -> list[FieldRef]:
    """Find <[ds].[field]> placeholders in formatted text."""
    out = []
    for m in re.finditer(r"<(\[(?:[^\]]|\]\])*\](?:\.\[(?:[^\]]|\]\])*\])*)>", text):
        out.append(parse_field_ref(m.group(1)))
    return out


def formula_field_refs(formula: Optional[str]) -> list[str]:
    """Bracketed identifiers referenced by a Tableau formula, in first-seen order."""
    if not formula:
        return []
    seen: list[str] = []
    for m in _REF_TOKEN.finditer(formula):
        tok = m.group(0)
        if tok not in seen:
            seen.append(tok)
    return seen


# --------------------------------------------------------------------------
# Formatted text and styles
# --------------------------------------------------------------------------
def formatted_text(doc: TwbDocument, el: Optional[etree._Element]) -> Optional[FormattedText]:
    if el is None:
        return None
    ft = el if el.tag == "formatted-text" else el.find("formatted-text")
    if ft is None:
        return None
    runs = [FormattedRun(text=r.text or "", attributes=attrs(r)) for r in ft.findall("run")]
    text = "".join(r.text for r in runs)
    # Placeholders may be split across runs (e.g. title "<" + "[Parameters].[P]" + ">")
    return FormattedText(text=text, runs=runs, field_refs=field_refs_in_text(text), source=doc.ref(ft))


_QUALIFIERS = ("scope", "field", "class", "data-class", "id", "field-type")


def style_block(doc: TwbDocument, style_el: Optional[etree._Element]) -> StyleBlock:
    block = StyleBlock()
    if style_el is None:
        return block
    for rule in style_el.findall("style-rule"):
        element = rule.get("element")
        for child in rule:
            if child.tag == "format":
                a = attrs(child)
                block.formats.append(StyleFormat(
                    element=element, attr=a.pop("attr", ""), value=a.pop("value", None),
                    qualifiers=a, source=doc.ref(child)))
            elif child.tag == "encoding":
                palette = None
                cp = child.find("color-palette")
                if cp is not None:
                    palette = {**attrs(cp), "colors": [c.text for c in cp.findall("color")]}
                block.encodings.append(StyleEncoding(
                    element=element, attributes=attrs(child), palette=palette, source=doc.ref(child)))
    return block


def iter_with_tag(el: etree._Element, tags: Iterable[str]):
    tags = set(tags)
    for child in el:
        if child.tag in tags:
            yield child
