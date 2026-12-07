"""<datagraph> extraction (Tableau 2024.x+).

The datagraph wires value-producing nodes (e.g. the current value of a
parameter) to consuming nodes (e.g. an axis title) through guid edges. It is
how a workbook makes an axis title follow a parameter, so the static axis
title text stored in the worksheet style is only a fallback.

Node tags can carry a feature-flag prefix such as
``_.fcp.DatagraphNodeAxisTitle.true...axis-title-node``; it is stripped before
interpretation. Node kinds we do not understand are reported as unsupported.
"""
from __future__ import annotations

import re

from .parse_workbook import TwbDocument, attrs, parse_field_ref
from .schema import DynamicBinding, Unsupported

_FCP_PREFIX = re.compile(r"^_\.fcp\.[^.]+\.(?:true|false)\.\.\.")
KNOWN_NODES = {"axis-title-node", "single-value-field-node"}


def node_kind(tag: str) -> str:
    return _FCP_PREFIX.sub("", tag)


def extract_datagraph(doc: TwbDocument) -> tuple[list[DynamicBinding], list[Unsupported]]:
    bindings: list[DynamicBinding] = []
    unsupported: list[Unsupported] = []
    sheets = {w.find("simple-id").get("uuid"): w.get("name")
              for w in doc.root.findall("./worksheets/worksheet") if w.find("simple-id") is not None}

    for graph in doc.root.findall("./datagraph/graph"):
        outputs, inputs = {}, {}
        for n in graph.findall("./nodes/*"):
            kind = node_kind(n.tag)
            if kind not in KNOWN_NODES:
                unsupported.append(Unsupported(subject=f"datagraph:{kind}",
                                               reason="datagraph node kind not interpreted", source=doc.ref(n)))
                continue
            for k, v in n.attrib.items():
                if k.endswith("output-guid"):
                    outputs[v] = n
                elif k.endswith("input-guid"):
                    inputs[v] = n
        for e in graph.findall("./edges/edge"):
            src, dst = outputs.get(e.get("from")), inputs.get(e.get("to"))
            if src is None or dst is None:
                unsupported.append(Unsupported(subject="datagraph:edge",
                                               reason="edge endpoint not resolved to a known node",
                                               source=doc.ref(e)))
                continue
            dst_kind = node_kind(dst.tag)
            da = attrs(dst)
            bindings.append(DynamicBinding(
                kind="axis_title" if dst_kind == "axis-title-node" else dst_kind,
                worksheet=sheets.get(dst.get("sheet-identifier")),
                target_field=parse_field_ref(dst.get("fieldname")) if dst.get("fieldname") else None,
                target_attributes=da,
                bound_to=parse_field_ref(src.get("fieldname")) if src.get("fieldname") else None,
                source_node=doc.ref(src), target_node=doc.ref(dst)))
    return bindings, unsupported
